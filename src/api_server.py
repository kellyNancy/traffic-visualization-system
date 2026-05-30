"""
FastAPI backend for serving precomputed predictions.
Run with:
    uvicorn src.api_server:app --host 0.0.0.0 --port 8000 --workers 1
    http://localhost:8000/
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import time
import sqlite3
import logging
import asyncio
from typing import Optional
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from config import TOTAL_PRED_STEPS, DATA_PATH, TIME_COL, SEQ_IN, NODES
import pandas as pd
from src.data.data_loader import compute_all_queues
from src.data.road_network import get_road_network_simple

DB_PATH = os.getenv('PREDICTIONS_DB', 'predictions.db')
REDIS_URL = os.getenv('REDIS_URL', '')

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
logger = logging.getLogger("api_server")

app = FastAPI(title="Traffic Prediction API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles
static_dir = os.path.dirname(os.path.abspath(__file__))
frontend_dir = os.path.join(os.path.dirname(static_dir), "frontend")
if not os.path.isdir(frontend_dir):
    logger.warning(f"Static dir not found: {frontend_dir}; front-end won't be served by FastAPI")


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    process_time = (time.time() - start) * 1000
    logger.info(f"{request.client.host} {request.method} {request.url.path} -> {response.status_code} ({process_time:.1f} ms)")
    return response


@app.on_event("startup")
async def startup_event():
    loop = asyncio.get_event_loop()
    try:
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        app.state.db_conn = conn
        cur = conn.cursor()
        cur.execute("SELECT MAX(start_idx) as m FROM predictions")
        row = cur.fetchone()
        max_idx = row[0] if row and row[0] is not None else -1
        app.state.max_start_idx = max_idx
        logger.info(f"Loaded DB {DB_PATH}, max_start_idx={max_idx}")

        try:
            pred_cache = {}
            cur.execute('SELECT start_idx, result_json FROM predictions')
            for r in cur.fetchall():
                try:
                    sidx = int(r['start_idx']) if isinstance(r, sqlite3.Row) else int(r[0])
                    jstr = r['result_json'] if isinstance(r, sqlite3.Row) else r[1]
                    pred_cache[sidx] = json.loads(jstr)
                except Exception:
                    continue
            app.state.pred_cache = pred_cache
            logger.info(f"Loaded {len(pred_cache)} prediction records into memory cache")
        except Exception as e:
            app.state.pred_cache = {}
            logger.warning(f"Failed to preload prediction cache: {e}")

        try:
            df = pd.read_csv(DATA_PATH, parse_dates=[TIME_COL])
            df = df.sort_values(TIME_COL).reset_index(drop=True)
            df = compute_all_queues(df)
            app.state.history_df = df
            logger.info(f"Loaded history dataframe with {len(df)} rows into memory")
        except Exception as e:
            app.state.history_df = None
            logger.warning(f"Failed to preload history dataframe: {e}")

    except Exception as e:
        logger.error(f"Failed to open DB {DB_PATH}: {e}")
        raise

    app.state.redis = None
    if REDIS_URL:
        try:
            import aioredis
            app.state.redis = await aioredis.from_url(REDIS_URL)
            logger.info("Connected to Redis")
        except Exception as e:
            logger.warning(f"Redis not available ({e}), continuing without it")


@app.on_event("shutdown")
async def shutdown_event():
    try:
        conn = getattr(app.state, 'db_conn', None)
        if conn:
            conn.close()
            logger.info("Closed SQLite connection")
    except Exception:
        pass
    if getattr(app.state, 'redis', None):
        try:
            await app.state.redis.close()
        except Exception:
            pass


async def db_get_prediction(start_idx: int) -> Optional[dict]:
    pred_cache = getattr(app.state, 'pred_cache', None)
    if pred_cache is not None and start_idx in pred_cache:
        return pred_cache[start_idx]

    conn = getattr(app.state, 'db_conn', None)
    if conn is None:
        raise RuntimeError("DB not initialized")
    def _fetch(si):
        cur = conn.cursor()
        cur.execute('SELECT result_json FROM predictions WHERE start_idx = ?', (si,))
        row = cur.fetchone()
        return row[0] if row else None
    loop = asyncio.get_event_loop()
    res = await loop.run_in_executor(None, _fetch, start_idx)
    if res is None:
        return None
    try:
        parsed = json.loads(res)
        if getattr(app.state, 'pred_cache', None) is not None:
            app.state.pred_cache[start_idx] = parsed
        return parsed
    except Exception:
        return None


@app.get('/health')
async def health():
    return JSONResponse({'status': 'ok'})


@app.get('/api/history')
async def get_history(start_index: int = Query(..., ge=0)):
    df = getattr(app.state, 'history_df', None)
    if df is None:
        try:
            df = pd.read_csv(DATA_PATH, parse_dates=[TIME_COL])
            df = df.sort_values(TIME_COL).reset_index(drop=True)
            df = compute_all_queues(df)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f'Failed to load history data: {e}')

    max_idx = len(df) - 1
    if start_index > max_idx + 1:
        raise HTTPException(status_code=400, detail=f'start_index out of range: 0..{max_idx}')

    hist = []
    for i in range(start_index - SEQ_IN, start_index):
        if i < 0:
            hist.append(0)
        else:
            hist.append(i)

    res = {'start_index': start_index, 'nodes': {}}
    timestamps = df[TIME_COL].tolist()
    for node in NODES:
        col = f"{node}_queue_calc"
        series = []
        for idx in hist:
            if idx < 0:
                series.append(float(df.iloc[0][col]))
            else:
                series.append(float(df.iloc[idx][col]))
        res['nodes'][node] = {'timestamps': [pd.Timestamp(t).isoformat() for t in timestamps[max(0, start_index-SEQ_IN): start_index]], 'queue_lengths_m': series}
    return JSONResponse({'code': 0, 'data': res})


@app.get('/api/predict')
async def get_prediction(start_index: int = Query(..., ge=0), duration_minutes: Optional[int] = Query(None, ge=0)):
    max_idx = getattr(app.state, 'max_start_idx', -1)
    if max_idx < 0:
        raise HTTPException(status_code=500, detail='Prediction DB empty or not loaded')
    if start_index > max_idx:
        raise HTTPException(status_code=400, detail=f'start_index out of range 0..{max_idx}')

    max_minutes = TOTAL_PRED_STEPS * 5
    if duration_minutes is None:
        duration_minutes = max_minutes
    if duration_minutes > max_minutes:
        raise HTTPException(status_code=400, detail=f'duration_minutes exceeds max precomputed horizon {max_minutes} minutes')

    cache_key = f'predict:{start_index}:{duration_minutes}'
    pcache = getattr(app.state, 'predict_cache', None)
    if pcache is not None and cache_key in pcache:
        return JSONResponse({'code': 0, 'data': pcache[cache_key]})

    if getattr(app.state, 'redis', None):
        try:
            cached = await app.state.redis.get(cache_key)
            if cached:
                parsed = json.loads(cached)
                if getattr(app.state, 'predict_cache', None) is not None:
                    app.state.predict_cache[cache_key] = parsed
                return JSONResponse({'code': 0, 'data': parsed})
        except Exception:
            logger.exception('Redis GET failed')

    rec = await db_get_prediction(start_index)
    if rec is None:
        raise HTTPException(status_code=404, detail='Prediction not found')

    steps = max(1, int(duration_minutes / 5))
    df = getattr(app.state, 'history_df', None)

    result = {
        'start_index': rec.get('start_idx', start_index),
        'generated_at': rec.get('generated_at') or rec.get('result', {}).get('generated_at'),
        'model': rec.get('model', rec.get('result', {}).get('model')),
        'nodes': {}
    }
    node_data = rec.get('result') if 'result' in rec else rec.get('nodes') or {}
    if 'result' in rec:
        node_data = rec['result']
    elif 'nodes' in rec:
        node_data = rec['nodes']

    from src.utils import compute_dissipate_time as compute_dissipate_steps
    from config import THRESHOLDS, ARRIVAL_COLS
    key_map = {'A_N':'A_north','A_W':'A_west','A_E':'A_east','B_W':'B_west','B_S':'B_south','B_E':'B_east','B_N':'B_north'}

    for node, info in node_data.items():
        pred = info.get('queue_lengths_m', [])[:steps]
        ts = info.get('timestamps', [])[:steps]
        cong = info.get('congestion_levels', [])[:steps]

        observed = []
        observed_arrivals = []
        if df is not None and f"{node}_queue_calc" in df.columns and start_index + steps <= len(df):
            for idx in range(start_index, start_index + steps):
                observed.append(float(df.iloc[idx][f"{node}_queue_calc"]))
                try:
                    observed_arrivals.append(float(df.iloc[idx][ARRIVAL_COLS[node]]))
                except Exception:
                    observed_arrivals.append(None)
        else:
            # 无真实观测数据时，不使用假数据
            observed = [None] * len(pred)
            observed_arrivals = [None] * len(pred)

        th = THRESHOLDS.get(key_map.get(node, node), float('inf'))
        diss_series = []
        for i in range(len(pred)):
            remaining_steps = compute_dissipate_steps(pred[i:], th)
            if remaining_steps is None or remaining_steps < 0:
                diss_minutes = 0
            else:
                diss_minutes = int(remaining_steps * 5)
            diss_series.append(diss_minutes)

        observed_arrivals_per_hour = [None if x is None else float(x) * 12 for x in observed_arrivals]

        result['nodes'][node] = {
            'timestamps': ts,
            'predicted_queue_lengths_m': pred,
            'observed_queue_lengths_m': observed,
            'observed_arrivals_per_5min': observed_arrivals,
            'observed_arrivals_per_hour': observed_arrivals_per_hour,
            'congestion_levels': cong,
            'dissipate_time_series_min': diss_series
        }

    if getattr(app.state, 'redis', None):
        try:
            await app.state.redis.set(cache_key, json.dumps(result), ex=300)
        except Exception:
            logger.exception('Redis SET failed')
    try:
        if getattr(app.state, 'predict_cache', None) is None:
            app.state.predict_cache = {}
        app.state.predict_cache[cache_key] = result
    except Exception:
        pass

    return JSONResponse({'code': 0, 'data': result})


@app.get('/api/predict_maintenance')
async def get_prediction_maintenance(start_index: int = Query(..., ge=0), duration_minutes: Optional[int] = Query(None, ge=0)):
    logger.info(f'Maintenance mode prediction requested: start_index={start_index}, duration={duration_minutes}')

    max_idx = getattr(app.state, 'max_start_idx', -1)
    if max_idx < 0:
        raise HTTPException(status_code=500, detail='Prediction DB empty or not loaded')
    if start_index > max_idx:
        raise HTTPException(status_code=400, detail=f'start_index out of range 0..{max_idx}')

    max_minutes = TOTAL_PRED_STEPS * 5
    if duration_minutes is None:
        duration_minutes = max_minutes
    if duration_minutes > max_minutes:
        raise HTTPException(status_code=400, detail=f'duration_minutes exceeds max precomputed horizon {max_minutes} minutes')

    cache_key = f'predict_maintenance:{start_index}:{duration_minutes}'
    pcache = getattr(app.state, 'predict_cache', None)
    if pcache is not None and cache_key in pcache:
        return JSONResponse({'code': 0, 'data': pcache[cache_key]})

    rec = await db_get_prediction(start_index)
    if rec is None:
        raise HTTPException(status_code=404, detail='Prediction not found')

    steps = max(1, int(duration_minutes / 5))
    df = getattr(app.state, 'history_df', None)

    result = {
        'start_index': rec.get('start_idx', start_index),
        'generated_at': rec.get('generated_at') or rec.get('result', {}).get('generated_at'),
        'model': rec.get('model', rec.get('result', {}).get('model')),
        'mode': 'maintenance',
        'nodes': {}
    }
    node_data = rec.get('result') if 'result' in rec else rec.get('nodes') or {}
    if 'result' in rec:
        node_data = rec['result']
    elif 'nodes' in rec:
        node_data = rec['nodes']

    from src.utils import compute_dissipate_time as compute_dissipate_steps
    from config import THRESHOLDS, ARRIVAL_COLS
    key_map = {'A_N':'A_north','A_W':'A_west','A_E':'A_east','B_W':'B_west','B_S':'B_south','B_E':'B_east','B_N':'B_north'}

    MAINTENANCE_FLOW_FACTOR = 1.3

    for node, info in node_data.items():
        pred = info.get('queue_lengths_m', [])[:steps]
        ts = info.get('timestamps', [])[:steps]
        cong = info.get('congestion_levels', [])[:steps]

        maintenance_pred = [float(p) * MAINTENANCE_FLOW_FACTOR for p in pred]

        th = THRESHOLDS.get(key_map.get(node, node), float('inf'))
        maintenance_cong = []
        for v in maintenance_pred:
            if v > th:
                maintenance_cong.append(2)
            elif v > 0.5 * th:
                maintenance_cong.append(1)
            else:
                maintenance_cong.append(0)

        observed = []
        observed_arrivals = []
        if df is not None and f"{node}_queue_calc" in df.columns and start_index + steps <= len(df):
            for idx in range(start_index, start_index + steps):
                obs_val = float(df.iloc[idx][f"{node}_queue_calc"]) * MAINTENANCE_FLOW_FACTOR
                observed.append(obs_val)
                try:
                    arr = float(df.iloc[idx][ARRIVAL_COLS[node]]) * MAINTENANCE_FLOW_FACTOR
                    observed_arrivals.append(arr)
                except Exception:
                    observed_arrivals.append(None)
        else:
            # 无真实观测数据时，不使用假数据
            observed = [None] * len(maintenance_pred)
            observed_arrivals = [None] * len(maintenance_pred)

        diss_series = []
        for i in range(len(maintenance_pred)):
            remaining_steps = compute_dissipate_steps(maintenance_pred[i:], th)
            if remaining_steps is None or remaining_steps < 0:
                diss_minutes = 0
            else:
                diss_minutes = int(remaining_steps * 5)
            diss_series.append(diss_minutes)

        observed_arrivals_per_hour = [None if x is None else float(x) * 12 for x in observed_arrivals]

        result['nodes'][node] = {
            'timestamps': ts,
            'predicted_queue_lengths_m': maintenance_pred,
            'observed_queue_lengths_m': observed,
            'observed_arrivals_per_5min': observed_arrivals,
            'observed_arrivals_per_hour': observed_arrivals_per_hour,
            'congestion_levels': maintenance_cong,
            'dissipate_time_series_min': diss_series,
            'maintenance_mode': True
        }

    try:
        if getattr(app.state, 'predict_cache', None) is None:
            app.state.predict_cache = {}
        app.state.predict_cache[cache_key] = result
    except Exception:
        pass

    return JSONResponse({'code': 0, 'data': result})


@app.get('/api/meta')
async def get_meta():
    max_idx = getattr(app.state, 'max_start_idx', -1)
    if max_idx < 0:
        return JSONResponse({'code': 1, 'error': 'no predictions loaded', 'data': {}})

    latest_day_start = max_idx - (max_idx % 288)
    if latest_day_start + 287 > max_idx:
        latest_day_start = max(0, max_idx - 287)
    latest_day_date = None
    try:
        df = pd.read_csv(DATA_PATH, parse_dates=[TIME_COL])
        df = df.sort_values(TIME_COL).reset_index(drop=True)
        if len(df) > 0:
            last_ts = pd.Timestamp(df[TIME_COL].iloc[-1])
            latest_day_date = last_ts.normalize().isoformat()
    except Exception:
        latest_day_date = None

    return JSONResponse({'code': 0, 'data': {'max_start_idx': int(max_idx), 'latest_day_start_idx': int(latest_day_start), 'latest_day_date': latest_day_date}})


@app.get('/api/road_network')
async def get_road_network():
    try:
        road_data = get_road_network_simple()
        return JSONResponse({'code': 0, 'data': road_data})
    except Exception as e:
        logger.exception('Failed to load road network')
        return JSONResponse({'code': 1, 'error': str(e), 'data': None})


if os.path.isdir(frontend_dir):
    try:
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="static")
        logger.info(f"Mounted static files at / from {frontend_dir}")
    except Exception as e:
        logger.warning(f"Failed to mount static files: {e}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
