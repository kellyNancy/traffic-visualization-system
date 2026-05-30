from .lstm_model import LSTMTimeSeriesModel
from .stgcn_model import STGCNModel

__all__ = ['LSTMTimeSeriesModel', 'STGCNModel']


def get_model_class(model_name):
    if model_name == 'LSTMTimeSeriesModel':
        return LSTMTimeSeriesModel
    elif model_name == 'STGCNModel':
        return STGCNModel
    else:
        raise ValueError(f"Unknown model: {model_name}")
