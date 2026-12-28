"""Chronological evaluation. Models never see a month later than the one being forecast."""

import numpy as np
import pandas as pd
from sklearn.base import clone

from gridwise.evaluation import metrics
from gridwise.feature_engineering import daily as daily_features
from gridwise.forecasting.models import (
    BASELINES,
    DAILY_BASELINES,
    daily_baseline,
    learned_models,
    monthly_baseline,
)


def score_monthly(table: pd.DataFrame, predicted: np.ndarray) -> dict[str, float]:
    """Errors relative to each client's recent level, so large clients do not dominate.

    MAE, RMSE and R2 use actual/level, so MAE of 0.08 means "8% of recent daily use".
    WAPE is on raw consumption and therefore reflects the largest clients.
    """
    level = table["level"].to_numpy()
    actual = table["actual"].to_numpy()
    scores = metrics.summary(actual / level, predicted / level)
    scores["wape"] = metrics.wape(actual, predicted)
    return scores


def predict_monthly(model, table: pd.DataFrame, features: list[str]) -> np.ndarray:
    return table["level"].to_numpy() * np.exp(model.predict(table[features]))


def rolling_origin(table: pd.DataFrame, features: list[str], months, include_xgboost=True):
    """Refit before every month in `months` and forecast that month only."""
    collected: dict[str, list[np.ndarray]] = {}
    truth = []
    for month in months:
        train = table[table["month"] < month]
        fold = table[table["month"] == month]
        truth.append(fold)
        for name in BASELINES:
            collected.setdefault(name, []).append(monthly_baseline(name, fold))
        for name, model in learned_models(include_xgboost).items():
            fitted = clone(model).fit(train[features], train["target"])
            collected.setdefault(name, []).append(predict_monthly(fitted, fold, features))
    folds = pd.concat(truth)
    return folds, {name: np.concatenate(parts) for name, parts in collected.items()}


def score_all(table: pd.DataFrame, forecasts: dict[str, np.ndarray]) -> pd.DataFrame:
    return pd.DataFrame({name: score_monthly(table, p) for name, p in forecasts.items()}).T


def holdout(train: pd.DataFrame, test: pd.DataFrame, features: list[str], include_xgboost=True):
    forecasts = {name: monthly_baseline(name, test) for name in BASELINES}
    for name, model in learned_models(include_xgboost).items():
        fitted = clone(model).fit(train[features], train["target"])
        forecasts[name] = predict_monthly(fitted, test, features)
    return forecasts


def daily_split_scores(daily: pd.Series, train_end: str, test_start: str, test_end: str, include_xgboost=True):
    """Fit on days up to train_end and score on [test_start, test_end]."""
    table = daily_features.build(daily).dropna(subset=[*daily_features.FEATURES, "actual"])
    train, test = table.loc[:train_end], table.loc[test_start:test_end]
    forecasts = {name: daily_baseline(name, test) for name in DAILY_BASELINES}
    for name, model in learned_models(include_xgboost).items():
        fitted = clone(model).fit(train[daily_features.FEATURES], train["actual"])
        forecasts[name] = fitted.predict(test[daily_features.FEATURES])
    scores = pd.DataFrame({name: metrics.summary(test["actual"], p) for name, p in forecasts.items()}).T
    return test, forecasts, scores
