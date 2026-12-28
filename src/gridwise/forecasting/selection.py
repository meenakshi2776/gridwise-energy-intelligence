"""Model choice: take the simplest model whose validation MAE is close to the best."""

import pandas as pd

SIMPLEST_FIRST = [
    "Naive",
    "Moving average",
    "Same month last year",
    "Linear regression",
    "Random forest",
    "Gradient boosting",
    "XGBoost",
]
TOLERANCE = 0.02


def choose(scores: pd.DataFrame, tolerance: float = TOLERANCE) -> str:
    limit = scores["mae"].min() * (1 + tolerance)
    for name in SIMPLEST_FIRST:
        if name in scores.index and scores.loc[name, "mae"] <= limit:
            return name
    raise ValueError("no known model in the score table")
