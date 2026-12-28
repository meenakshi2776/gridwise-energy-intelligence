"""Flag unusual days in daily readings."""

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from gridwise.config import RANDOM_STATE

WINDOW = 28
MIN_WINDOW = 14
Z_LIMIT = 3.5
FOREST_MIN_DAYS = 90
FOREST_SHARE = 0.02


def rolling_scores(daily: pd.Series) -> pd.DataFrame:
    """Compare each day with the 28 days before it, never with days after it."""
    daily = daily.asfreq("D")
    past = daily.shift(1).rolling(WINDOW, min_periods=MIN_WINDOW)
    typical = past.median()
    spread = past.apply(lambda w: np.nanmedian(np.abs(w - np.nanmedian(w))), raw=True) * 1.4826
    floor = (0.10 * typical).clip(lower=0.1)
    frame = pd.DataFrame({"units_kwh": daily, "typical": typical})
    frame["z"] = (daily - typical) / np.maximum(spread, floor)
    frame["rolling_flag"] = frame["z"].abs() >= Z_LIMIT
    return frame


def forest_flags(scores: pd.DataFrame) -> pd.Series:
    """Isolation Forest on level, change since yesterday, and change since last week."""
    flags = pd.Series(False, index=scores.index)
    use, typical = scores["units_kwh"], scores["typical"].where(scores["typical"] > 0)
    features = pd.DataFrame(
        {
            "level": use / typical,
            "day_change": (use - use.shift(1)) / typical,
            "week_change": (use - use.shift(7)) / typical,
        }
    ).dropna()
    if len(features) < FOREST_MIN_DAYS:
        return flags
    forest = IsolationForest(n_estimators=100, contamination=FOREST_SHARE, random_state=RANDOM_STATE)
    flags.loc[features.index] = forest.fit_predict(features) == -1
    return flags


def find_unusual_days(daily: pd.Series) -> pd.DataFrame:
    """Days flagged by the rolling check, with Isolation Forest as a second opinion."""
    scores = rolling_scores(daily)
    scores["forest_flag"] = forest_flags(scores)
    flagged = scores[scores["rolling_flag"]].copy()
    flagged["direction"] = np.where(flagged["z"] > 0, "high", "low")
    flagged["change"] = flagged["units_kwh"] / flagged["typical"] - 1
    return flagged
