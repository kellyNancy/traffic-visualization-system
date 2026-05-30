import pandas as pd
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader
from sklearn.preprocessing import StandardScaler
from config import *


def compute_green_seconds_per_cycle(node):
    if node.startswith('A'):
        if node == 'A_N':
            return SIGNAL_A['phases']['N_left']['green']
        else:
            return SIGNAL_A['phases']['EW_straight']['green']
    else:
        phase_map = {'B_W':'W', 'B_S':'S', 'B_E':'E', 'B_N':'N'}
        return SIGNAL_B['phases'][phase_map[node]]['green']


def compute_node_service_capacity(node):
    green_per_cycle = compute_green_seconds_per_cycle(node)
    cycle = SIGNAL_A['cycle'] if node.startswith('A') else SIGNAL_B['cycle']
    lost_time = 4.0
    effective_green = max(green_per_cycle - lost_time, 0.0)
    green_ratio = effective_green / cycle
    utilization = 0.85
    node_multiplier = NODE_SAT_MULTIPLIER.get(node, 1.0)
    base_service_rate = LANE_COUNTS[node] * SAT_FLOW_PER_LANE * node_multiplier * green_ratio * utilization
    return base_service_rate / 3600.0 * 300.0


def add_queue_lag_features(df, lags=1):
    for node in NODES:
        queue_col = f"{node}_queue_calc"
        for lag in range(1, lags + 1):
            lag_col = f"{node}_queue_lag{lag}"
            if lag_col not in df.columns:
                df[lag_col] = df[queue_col].shift(lag).fillna(0.0)
            if lag_col not in FEATURE_COLS[node]:
                FEATURE_COLS[node].append(lag_col)
    return df


def compute_cumulative_queue(df, node, arrival_col, veh_len=VEHICLE_LEN_M, max_queue_m=None):
    from config import THRESHOLDS, SAT_FLOW_PER_LANE, LANE_COUNTS, SIGNAL_A, SIGNAL_B
    
    lanes = LANE_COUNTS[node]
    green_per_cycle = compute_green_seconds_per_cycle(node)
    cycle = SIGNAL_A['cycle'] if node.startswith('A') else SIGNAL_B['cycle']
    
    lost_time = 4.0
    effective_green = max(green_per_cycle - lost_time, 0.0)
    green_ratio = effective_green / cycle
    utilization = 0.85
    node_multiplier = NODE_SAT_MULTIPLIER.get(node, 1.0)
    base_service_rate = lanes * SAT_FLOW_PER_LANE * node_multiplier * green_ratio * utilization
    service_rate_per_sec = base_service_rate / 3600.0
    
    if max_queue_m is None:
        node_key = {'A_N':'A_north', 'A_W':'A_west', 'A_E':'A_east', 
                   'B_W':'B_west', 'B_S':'B_south', 'B_E':'B_east', 'B_N':'B_north'}[node]
        max_queue_m = THRESHOLDS.get(node_key, 1500.0)
    if np.isinf(max_queue_m):
        max_queue_m = 1500.0
    max_queue_veh = max_queue_m / veh_len
    
    arrivals = df[arrival_col].values.astype(float)
    queue_veh = np.zeros_like(arrivals, dtype=float)
    
    dt = 1.0
    steps_per_5min = int(300 / dt)
    
    for t in range(len(arrivals)):
        current_queue = queue_veh[t-1] if t > 0 else 0.0
        for step in range(steps_per_5min):
            arrival_rate = arrivals[t] / 300.0
            arrived = arrival_rate * dt
            queue_ratio = min(current_queue / max_queue_veh, 1.0)
            efficiency = 1.0 - 0.5 * queue_ratio
            current_service_rate = service_rate_per_sec * efficiency
            departed = min(current_service_rate * dt, current_queue)
            current_queue = max(0, current_queue + arrived - departed)
            current_queue = min(current_queue, max_queue_veh)
        queue_veh[t] = current_queue
    
    queue_m = queue_veh * veh_len
    return pd.Series(queue_m, index=df.index)


def compute_all_queues(df):
    df = df.copy()
    for node, (inter, phase) in LANE_PHASE_MAP.items():
        arrival_col = ARRIVAL_COLS[node]
        if arrival_col not in df.columns:
            print(f"警告：节点 {node} 缺少到达列 {arrival_col}，跳过")
            continue
        queue_name = f"{node}_queue_calc"
        df[queue_name] = compute_cumulative_queue(df, node, arrival_col)
    return df


def add_capacity_features(df):
    for node in NODES:
        queue_col = f"{node}_queue_calc"
        arrival_col = ARRIVAL_COLS[node]
        service_capacity_col = f"{node}_service_capacity"
        capacity_diff_col = f"{node}_arrival_capacity_diff"
        queue_ratio_col = f"{node}_queue_ratio"
        effective_capacity_col = f"{node}_effective_service_capacity"

        service_capacity = compute_node_service_capacity(node)
        max_queue_m = THRESHOLDS.get(
            {'A_N':'A_north', 'A_W':'A_west', 'A_E':'A_east',
             'B_W':'B_west', 'B_S':'B_south', 'B_E':'B_east', 'B_N':'B_north'}[node],
            1500.0
        )
        if np.isinf(max_queue_m):
            max_queue_m = 1500.0

        df[service_capacity_col] = service_capacity
        df[capacity_diff_col] = df[arrival_col].fillna(0.0) - service_capacity
        q_m = df[queue_col].fillna(0.0)
        df[queue_ratio_col] = np.clip(q_m / max_queue_m, 0.0, 1.0)
        df[effective_capacity_col] = service_capacity * (1.0 - 0.5 * df[queue_ratio_col])

        for col in [service_capacity_col, capacity_diff_col, queue_ratio_col, effective_capacity_col]:
            if col not in FEATURE_COLS[node]:
                FEATURE_COLS[node].append(col)
    return df


def load_and_preprocess():
    df = pd.read_csv(DATA_PATH, parse_dates=[TIME_COL])
    df = df.sort_values(TIME_COL).reset_index(drop=True)
    
    df = compute_all_queues(df)
    df = add_queue_lag_features(df, lags=QUEUE_LAG_STEPS)
    df = add_capacity_features(df)

    node_features = []
    for node in NODES:
        cols = FEATURE_COLS[node]
        exist_cols = [c for c in cols if c in df.columns]
        missing = [c for c in cols if c not in df.columns]
        for m in missing:
            df[m] = 0.0
        node_features.append(df[cols].values)
    features = np.stack(node_features, axis=1)
    
    target_cols = [f"{node}_queue_calc" for node in NODES]
    for col in target_cols:
        if col not in df.columns:
            raise ValueError(f"目标列 {col} 缺失，请检查 compute_all_queues 函数")
    target = df[target_cols].values
    
    nan_idx = np.isnan(features).any(axis=(1,2)) | np.isnan(target).any(axis=1)
    features = features[~nan_idx]
    target = target[~nan_idx]
    
    scaler_x = StandardScaler()
    scalers_y = [StandardScaler() for _ in range(N_NODES)]
    target_scaled = np.zeros_like(target)
    for i in range(N_NODES):
        node_target = target[:, i].reshape(-1, 1)
        target_scaled[:, i] = scalers_y[i].fit_transform(node_target).flatten()
    
    F = features.shape[2]
    features_reshaped = features.reshape(-1, F)
    features_scaled = scaler_x.fit_transform(features_reshaped).reshape(-1, N_NODES, F)
    
    return features_scaled, target_scaled, scaler_x, scalers_y, target


def load_raw_features():
    df = pd.read_csv(DATA_PATH, parse_dates=[TIME_COL])
    df = df.sort_values(TIME_COL).reset_index(drop=True)
    df = compute_all_queues(df)
    df = add_queue_lag_features(df, lags=QUEUE_LAG_STEPS)
    df = add_capacity_features(df)

    node_features = []
    for node in NODES:
        cols = FEATURE_COLS[node]
        for m in cols:
            if m not in df.columns:
                df[m] = 0.0
        node_features.append(df[cols].values)
    features = np.stack(node_features, axis=1)
    return features


class TrafficDataset(Dataset):
    def __init__(self, features, target, seq_in, seq_out, indices=None):
        self.features = torch.FloatTensor(features)
        self.target = torch.FloatTensor(target)
        self.seq_in = seq_in
        self.seq_out = seq_out
        if indices is None:
            self.indices = np.arange(len(self.features) - self.seq_in - self.seq_out + 1)
        else:
            self.indices = np.array(indices, dtype=int)
        
    def __len__(self):
        return len(self.indices)
    
    def __getitem__(self, idx):
        i = self.indices[idx]
        x = self.features[i:i+self.seq_in]
        y = self.target[i+self.seq_in:i+self.seq_in+self.seq_out]
        return x, y


def get_dataloaders():
    features, target, scaler_x, scalers_y, raw_target = load_and_preprocess()
    full_days = len(features) // DAY_STEPS
    if full_days < 2:
        raise ValueError("数据量不足，至少需要 2 个完整日 (2 x 288 步) 来构造训练/验证集")

    full_length = full_days * DAY_STEPS
    features = features[:full_length]
    target = target[:full_length]
    raw_target = raw_target[:full_length]

    if full_days >= 13:
        train_end = 11 * DAY_STEPS
        val_start = train_end
        val_end = val_start + DAY_STEPS
        test_start = val_end
        test_end = test_start + DAY_STEPS

        train_feat = features[:train_end]
        train_tar = target[:train_end]

        val_feat = features[val_start:val_end]
        val_tar = target[val_start:val_end]

        test_feat = features[test_start:test_end]
        test_tar = target[test_start:test_end]

        test_prev_day_raw = raw_target[test_start:test_end]
    else:
        valid_start = (full_days - 1) * DAY_STEPS
        train_feat = features[:valid_start]
        train_tar = target[:valid_start]

        target_start = EVENING_PEAK_INPUT_START_STEPS[-1]
        input_start = target_start - SEQ_IN
        if input_start < 0:
            print(f"警告: SEQ_IN={SEQ_IN} 过大，调整输入起点为 0")
            input_start = 0
            target_start = SEQ_IN

        val_feat_start = full_length - DAY_STEPS - SEQ_IN + input_start
        val_feat = features[val_feat_start: full_length]
        val_tar = target[val_feat_start: full_length]

        test_indices = [target_start - input_start]
        prev_day_raw = raw_target[full_length - DAY_STEPS: full_length]
        test_prev_day_raw = prev_day_raw[target_start: target_start + SEQ_OUT].reshape(1, SEQ_OUT, -1)

        test_feat = val_feat
        test_tar = val_tar

    train_set = TrafficDataset(train_feat, train_tar, SEQ_IN, SEQ_OUT)
    val_set = TrafficDataset(val_feat, val_tar, SEQ_IN, SEQ_OUT)
    test_set = TrafficDataset(test_feat, test_tar, SEQ_IN, SEQ_OUT)

    train_loader = DataLoader(train_set, batch_size=BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_set, batch_size=BATCH_SIZE, shuffle=False)
    test_loader = DataLoader(test_set, batch_size=BATCH_SIZE, shuffle=False)

    return train_loader, val_loader, test_loader, scaler_x, scalers_y, test_prev_day_raw
