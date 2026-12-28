"""Candidate forecasters for the monthly and daily tasks."""

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from gridwise.config import RANDOM_STATE

BASELINES = ("Naive", "Moving average", "Same month last year")
DAILY_BASELINES = ("Naive", "Moving average")


def learned_models(include_xgboost: bool = False) -> dict:
    models = {
        "Linear regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Random forest": RandomForestRegressor(
            n_estimators=300, min_samples_leaf=10, n_jobs=-1, random_state=RANDOM_STATE
        ),
        "Gradient boosting": GradientBoostingRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=3,
            subsample=0.8,
            loss="huber",
            random_state=RANDOM_STATE,
        ),
    }
    if include_xgboost:
        from xgboost import XGBRegressor

        models["XGBoost"] = XGBRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=3,
            subsample=0.8,
            random_state=RANDOM_STATE,
        )
    return models


def monthly_baseline(name: str, table: pd.DataFrame) -> np.ndarray:
    """Baseline forecasts in use per day."""
    column = {"Naive": "last", "Moving average": "level", "Same month last year": "same_month_last_year"}
    return table[column[name]].to_numpy()


def daily_baseline(name: str, table: pd.DataFrame) -> np.ndarray:
    column = {"Naive": "same_day_last_week", "Moving average": "week_mean"}
    return table[column[name]].to_numpy()
