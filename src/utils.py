import numpy as np
from config import THRESHOLDS


def compute_dissipate_time(future_queues, threshold):
    for i, q in enumerate(future_queues):
        if q <= threshold:
            return i+1
    return -1


def check_spillover(queue_value, node_name):
    th = THRESHOLDS.get(node_name, float('inf'))
    return queue_value > th
