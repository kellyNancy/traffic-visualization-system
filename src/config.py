import os
import numpy as np
import torch
import warnings
from datetime import datetime

THRESHOLDS = {
    "A_east": 1500.0,
    "A_west": float('inf'),
    "A_north": 500.0,
    "B_west": 1500.0,
    "B_south": 900.0,
    "B_east": 460.0,
    "B_north": 1100.0
}

DATA_PATH = "intersection_traffic_data_calibrated_v2.csv"
TIME_COL = "timestamp"
TRAIN_RATIO = 0.9
DAY_STEPS = 288
SEQ_IN = 144
PRED_HORIZON_HOURS = 4
SEQ_OUT = PRED_HORIZON_HOURS * 12
BATCH_SIZE = 16
EPOCHS = 100
LEARNING_RATE = 0.001
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
QUEUE_LAG_STEPS = 3
PEAK_LOSS_WEIGHT = 1.5

PRED_STEPS_PER_CALL = SEQ_OUT
TOTAL_PRED_STEPS = SEQ_OUT
EVENING_PEAK_INPUT_START_STEPS = [180, 192]

SAT_FLOW_PER_LANE = 1800

LANE_COUNTS = {
    'A_N': 2, 'A_W': 4, 'A_E': 4,
    'B_W': 4, 'B_S': 3, 'B_E': 2, 'B_N': 3
}
NODE_SAT_MULTIPLIER = {
    'A_N': 0.5,
    'A_W': 0.3,
    'A_E': 0.3,
    'B_W': 0.7,
    'B_S': 1.0,
    'B_E': 1.0,
    'B_N': 0.7
}

NODES = ['A_N', 'A_W', 'A_E', 'B_W', 'B_S', 'B_E', 'B_N']
N_NODES = len(NODES)

ADJ_MATRIX = torch.zeros(N_NODES, N_NODES)
ADJ_MATRIX[2, [0,1,3]] = 1
ADJ_MATRIX[3, [6,4,5,2]] = 1
ADJ_MATRIX = (ADJ_MATRIX + ADJ_MATRIX.T).clamp(0, 1)

FEATURE_COLS = {
    'A_N': ['A_north_arrival', 'A_left_output', 'A_west_arrival', 'A_east_arrival'],
    'A_W': ['A_west_arrival', 'A_left_output', 'A_north_arrival', 'A_east_arrival'],
    'A_E': ['A_east_arrival', 'A_left_output', 'A_north_arrival', 'A_west_arrival'],
    'B_W': ['B_west_arrival', 'B_west_output', 'B_north_arrival', 'B_east_arrival'],
    'B_S': ['B_south_arrival', 'B_south_arrival', 'B_north_arrival', 'B_west_arrival'],
    'B_E': ['B_east_arrival', 'B_east_arrival', 'B_north_arrival', 'B_west_arrival'],
    'B_N': ['B_north_arrival', 'B_north_arrival', 'B_south_arrival', 'B_west_arrival']
}

SIGNAL_A = {
    'cycle': 60,
    'phases': {
        'N_left': {'green': 21, 'yellow': 3, 'red': 36},
        'EW_straight': {'green': 33, 'yellow': 3, 'red': 24}
    }
}
SIGNAL_B = {
    'cycle': 158,
    'phases': {
        'E': {'green': 32, 'yellow': 3, 'red': 123},
        'S': {'green': 27, 'yellow': 3, 'red': 128},
        'N': {'green': 27, 'yellow': 3, 'red': 128},
        'W': {'green': 60, 'yellow': 3, 'red': 95}
    }
}

VEHICLE_LEN_M = 6.0

LANE_PHASE_MAP = {
    'A_N': ('A', 'N_left'),
    'A_W': ('A', 'EW_straight'),
    'A_E': ('A', 'EW_straight'),
    'B_W': ('B', 'W'),
    'B_S': ('B', 'S'),
    'B_E': ('B', 'E'),
    'B_N': ('B', 'N')
}

ARRIVAL_COLS = {
    'A_N': 'A_north_arrival',
    'A_W': 'A_west_arrival',
    'A_E': 'A_east_arrival',
    'B_W': 'B_west_arrival',
    'B_S': 'B_south_arrival',
    'B_E': 'B_east_arrival',
    'B_N': 'B_north_arrival'
}

CHECKPOINT_ROOT = "checkpoints"
MODEL_NAME = "LSTMTimeSeriesModel"
MODEL_DIR_NAME = "20260423_164855"


def get_model_checkpoint_dir(model_name, model_dir_name=None, allow_missing=False):
    base_dir = os.path.join(CHECKPOINT_ROOT, model_name)
    if model_dir_name:
        explicit_dir = os.path.join(base_dir, model_dir_name)
        if os.path.isdir(explicit_dir):
            return explicit_dir
        if allow_missing:
            if os.path.isdir(base_dir):
                subdirs = [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))]
                if subdirs:
                    fallback_dir = os.path.join(base_dir, sorted(subdirs)[-1])
                    warnings.warn(
                        f"指定的模型目录不存在：{explicit_dir}! 将回退到最新可用目录：{fallback_dir}。",
                        UserWarning
                    )
                    return fallback_dir
            warnings.warn(
                f"指定的模型目录不存在：{explicit_dir}! 将继续使用默认目录路径。",
                UserWarning
            )
            return explicit_dir
        raise FileNotFoundError(
            f"指定的模型目录不存在：{explicit_dir}\n"
            f"请检查 MODEL_NAME={model_name} 和 MODEL_DIR_NAME={model_dir_name} 是否匹配。"
        )
    if not os.path.isdir(base_dir):
        return base_dir
    subdirs = [d for d in os.listdir(base_dir) if os.path.isdir(os.path.join(base_dir, d))]
    if not subdirs:
        return base_dir
    latest_subdir = sorted(subdirs)[-1]
    return os.path.join(base_dir, latest_subdir)


MODEL_DIR = get_model_checkpoint_dir(MODEL_NAME, MODEL_DIR_NAME, allow_missing=True)
MODEL_PATH = os.path.join(MODEL_DIR, "best_model.pth")
SCALER_X_PATH = os.path.join(MODEL_DIR, "scaler_x.pth")
SCALER_Y_PATH = os.path.join(MODEL_DIR, "scaler_y.pth")
SCALERS_Y_PATH = os.path.join(MODEL_DIR, "scalers_y.pth")

MODEL_CHECKPOINT_DIRS = {
    "LSTMTimeSeriesModel": get_model_checkpoint_dir("LSTMTimeSeriesModel"),
    "STGCNModel": get_model_checkpoint_dir("STGCNModel"),
}
MODEL_PATHS = {name: os.path.join(path, "best_model.pth") for name, path in MODEL_CHECKPOINT_DIRS.items()}
SCALER_X_PATHS = {name: os.path.join(path, "scaler_x.pth") for name, path in MODEL_CHECKPOINT_DIRS.items()}
SCALER_Y_PATHS = {name: os.path.join(path, "scaler_y.pth") for name, path in MODEL_CHECKPOINT_DIRS.items()}
SCALERS_Y_PATHS = {name: os.path.join(path, "scalers_y.pth") for name, path in MODEL_CHECKPOINT_DIRS.items()}
AVAILABLE_MODELS = list(MODEL_CHECKPOINT_DIRS.keys())

STGCN_CONFIG = {
    'num_blocks': 2,
    't_kernel_size': 3,
    'num_filters': 64,
    'graph_conv_type': 'gcn',
    'cheb_k': 2,
    'dropout': 0.3,
}

MODEL_PARAMS = {
    "LSTMTimeSeriesModel": {"hidden_size": 128, "num_layers": 2},
    "STGCNModel": STGCN_CONFIG,
}

INF = 1e6
DIST_MATRIX = [
    [0,   100, 100, INF, INF, INF, INF],
    [100, 0,   100, INF, INF, INF, INF],
    [100, 100, 0,   1500, INF, INF, INF],
    [INF, INF, 1500,0,   100, 100, 100],
    [INF, INF, INF, 100, 0,   100, 100],
    [INF, INF, INF, 100, 100, 0,   100],
    [INF, INF, INF, 100, 100, 100, 0],
]


def compute_weighted_adjacency(dist_matrix, sigma=500.0):
    dist = np.array(dist_matrix)
    weights = np.exp(- (dist ** 2) / (sigma ** 2))
    weights[dist >= INF/2] = 0.0
    np.fill_diagonal(weights, 0.0)
    return weights


WEIGHTED_ADJ = compute_weighted_adjacency(DIST_MATRIX, sigma=500.0)


def normalized_laplacian(adj):
    adj = adj + np.eye(adj.shape[0])
    degree = np.sum(adj, axis=1)
    d_inv_sqrt = np.diag(1.0 / np.sqrt(degree + 1e-8))
    norm_adj = d_inv_sqrt @ adj @ d_inv_sqrt
    return norm_adj


NORM_ADJ = normalized_laplacian(WEIGHTED_ADJ)
NORM_ADJ = torch.FloatTensor(NORM_ADJ)
