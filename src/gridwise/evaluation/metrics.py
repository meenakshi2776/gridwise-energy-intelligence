"""Forecast error measures."""

import numpy as np


def _arrays(actual, predicted) -> tuple[np.ndarray, np.ndarray]:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    if actual.shape != predicted.shape:
        raise ValueError("actual and predicted must have the same length")
    if actual.size == 0:
        raise ValueError("cannot score an empty forecast")
    return actual, predicted


def mae(actual, predicted) -> float:
    actual, predicted = _arrays(actual, predicted)
    return float(np.mean(np.abs(actual - predicted)))


def rmse(actual, predicted) -> float:
    actual, predicted = _arrays(actual, predicted)
    return float(np.sqrt(np.mean((actual - predicted) ** 2)))


def mape(actual, predicted) -> float:
    """Mean absolute percentage error. Undefined when any actual value is zero."""
    actual, predicted = _arrays(actual, predicted)
    if np.any(actual == 0):
        return float("nan")
    return float(np.mean(np.abs((actual - predicted) / actual)) * 100)


def median_ape(actual, predicted) -> float:
    actual, predicted = _arrays(actual, predicted)
    if np.any(actual == 0):
        return float("nan")
    return float(np.median(np.abs((actual - predicted) / actual)) * 100)


def wape(actual, predicted) -> float:
    """Total absolute error as a share of total use."""
    actual, predicted = _arrays(actual, predicted)
    total = np.sum(np.abs(actual))
    return float(np.sum(np.abs(actual - predicted)) / total * 100) if total else float("nan")


def r2(actual, predicted) -> float:
    actual, predicted = _arrays(actual, predicted)
    spread = np.sum((actual - actual.mean()) ** 2)
    if spread == 0:
        return float("nan")
    return float(1 - np.sum((actual - predicted) ** 2) / spread)


def summary(actual, predicted) -> dict[str, float]:
    return {
        "mae": mae(actual, predicted),
        "rmse": rmse(actual, predicted),
        "mape": mape(actual, predicted),
        "median_ape": median_ape(actual, predicted),
        "wape": wape(actual, predicted),
        "r2": r2(actual, predicted),
    }
