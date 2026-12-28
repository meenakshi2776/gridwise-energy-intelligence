"""Features for forecasting daily use up to seven days ahead.

Every feature is at least seven days old, so one model covers the whole coming
week without feeding its own predictions back in.
"""

import numpy as np
import pandas as pd

HORIZON = 7
FEATURES = [
    "same_day_last_week",
    "same_day_two_weeks_ago",
    "week_mean",
    "four_week_mean",
    "four_week_max",
    "four_week_min",
    "is_weekend",
    "day_sin",
    "day_cos",
]


def build(daily: pd.Series) -> pd.DataFrame:
    """Feature table for a daily series, extended seven days past its end."""
    if not isinstance(daily.index, pd.DatetimeIndex):
        raise TypeError("daily series must have a DatetimeIndex")
    if daily.empty:
        raise ValueError("daily series is empty")
    daily = daily.asfreq("D")
    index = pd.date_range(daily.index[0], daily.index[-1] + pd.Timedelta(days=HORIZON), freq="D")
    extended = daily.reindex(index)
    known = extended.shift(HORIZON)

    table = pd.DataFrame(index=index)
    table["same_day_last_week"] = known
    table["same_day_two_weeks_ago"] = extended.shift(14)
    table["week_mean"] = known.rolling(7, min_periods=5).mean()
    month = known.rolling(28, min_periods=20)
    table["four_week_mean"] = month.mean()
    table["four_week_max"] = month.max()
    table["four_week_min"] = month.min()
    table["is_weekend"] = (index.dayofweek >= 5).astype(float)
    angle = 2 * np.pi * index.dayofyear / 365.25
    table["day_sin"], table["day_cos"] = np.sin(angle), np.cos(angle)
    table["actual"] = extended
    return table
