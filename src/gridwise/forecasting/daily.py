"""Seven-day forecast for users with daily readings.

Homes differ too much for one shared daily model, so each candidate is fitted to the
user's own readings and tested on their last 28 days. The simplest one close to the
best is used, following the same rule as the monthly models.
"""

from dataclasses import dataclass

import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from gridwise.config import RANDOM_STATE
from gridwise.evaluation import metrics
from gridwise.feature_engineering import daily as features
from gridwise.forecasting.models import daily_baseline
from gridwise.forecasting.predict import NotEnoughHistory
from gridwise.forecasting.selection import choose

MIN_ROWS = 90
TEST_DAYS = 28


@dataclass
class DailyForecast:
    forecast: pd.Series
    method: str
    scores: pd.DataFrame


def forecast_week(daily: pd.Series) -> DailyForecast:
    daily = daily.loc[daily.first_valid_index() : daily.last_valid_index()]
    if daily.empty:
        raise NotEnoughHistory("There are no daily readings to forecast from.")
    table = features.build(daily)
    columns = list(features.FEATURES)
    if daily.index[-1] - daily.index[0] < pd.Timedelta(days=365):
        # Under a year of data cannot separate season from trend.
        columns = [c for c in columns if c not in ("day_sin", "day_cos")]
    known = table.dropna(subset=[*columns, "actual"])
    if len(known) < MIN_ROWS:
        raise NotEnoughHistory(
            f"The seven-day forecast needs about {MIN_ROWS + 28} days of readings, enough to test it before showing it."
        )
    train, test = known.iloc[:-TEST_DAYS], known.iloc[-TEST_DAYS:]
    models = {
        "Linear regression": make_pipeline(StandardScaler(), LinearRegression()),
        "Random forest": RandomForestRegressor(n_estimators=100, min_samples_leaf=5, random_state=RANDOM_STATE),
    }
    trial = {name: daily_baseline(name, test) for name in ("Naive", "Moving average")}
    for name, model in models.items():
        trial[name] = model.fit(train[columns], train["actual"]).predict(test[columns])
    scores = pd.DataFrame({name: metrics.summary(test["actual"], p) for name, p in trial.items()}).T
    method = choose(scores)

    future = table.iloc[-features.HORIZON:]
    if method in models:
        usable = future.dropna(subset=columns)
        values = pd.Series(models[method].fit(known[columns], known["actual"]).predict(usable[columns]), usable.index)
    else:
        values = pd.Series(daily_baseline(method, future), future.index).dropna()
    if values.empty:
        raise NotEnoughHistory("The last few weeks have too many gaps to forecast from.")
    return DailyForecast(values.clip(lower=0).astype(float), method, scores)
