"""Features for forecasting the next billing period.

Everything is expressed as average use per day, relative to the mean of the last
three periods. A 150 kWh flat and a 5,000 kWh shop then look alike to the model,
which is what lets a model trained on other customers be applied to a new one.

Calendar month is deliberately not a feature: the training data is Portuguese, and
its seasons are not those of, say, Telangana. Seasonality comes only from the
customer's own figures a year earlier.
"""

import numpy as np
import pandas as pd

RECENT = ["lag_1", "lag_2", "lag_3", "recent_trend", "recent_spread"]
SEASONAL = [*RECENT, "last_year_level", "last_year_step"]
FEATURE_SETS = {"recent": RECENT, "seasonal": SEASONAL}
MIN_HISTORY = {"recent": 3, "seasonal": 13}


def features_from_history(history: np.ndarray) -> dict[str, float]:
    """Build one feature row from past values only, ordered oldest to newest."""
    history = np.asarray(history, dtype=float)
    if len(history) < 3:
        raise ValueError("at least three past periods are needed")
    last_three = history[-3:]
    if not np.all(np.isfinite(last_three)) or np.any(last_three <= 0):
        raise ValueError("the last three periods must be positive numbers")
    level = last_three.mean()
    logs = np.log(last_three / level)
    row = {
        "level": level,
        "lag_1": logs[2],
        "lag_2": logs[1],
        "lag_3": logs[0],
        "recent_trend": logs[2] - logs[0],
        "recent_spread": float(np.std(logs)),
        "last_year_level": np.nan,
        "last_year_step": np.nan,
    }
    if len(history) >= 13:
        same_period, period_before = history[-12], history[-13]
        if same_period > 0 and period_before > 0:
            row["last_year_level"] = np.log(same_period / level)
            row["last_year_step"] = np.log(same_period / period_before)
    return row


def build_training_table(monthly: pd.DataFrame) -> pd.DataFrame:
    """One row per client and target month, using only earlier months."""
    rows = []
    for client, group in monthly.sort_values("month").groupby("client", sort=False):
        values = group["use_per_day"].to_numpy()
        months = group["month"].to_numpy()
        for i in range(3, len(values)):
            if values[i] <= 0 or np.any(values[i - 3 : i] <= 0):
                continue
            row = features_from_history(values[:i])
            row.update(
                client=client,
                month=months[i],
                actual=values[i],
                target=np.log(values[i] / row["level"]),
                last=values[i - 1],
                same_month_last_year=values[i - 12] if i >= 12 else np.nan,
            )
            rows.append(row)
    return pd.DataFrame(rows)
