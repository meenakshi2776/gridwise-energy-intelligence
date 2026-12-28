"""Measure the daily anomaly checks by adding known disturbances to real readings.

No dataset here has labelled anomalies. The base series is the real household; the
disturbances are synthetic, and the results are labelled that way.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gridwise import config
from gridwise.anomaly_detection import daily as detector

FACTORS = [1.5, 2.0, 2.5, 3.0]
PER_RUN = 20
RUNS = 10


def main() -> None:
    series = pd.read_csv(config.HOUSEHOLD_DAILY, parse_dates=["date"], index_col="date")["units_kwh"]
    rng = np.random.default_rng(config.RANDOM_STATE)

    def flags(values):
        scores = detector.rolling_scores(values)
        return {"Rolling median": scores["rolling_flag"], "Isolation Forest": detector.forest_flags(scores)}

    untouched = flags(series)
    measured = series.notna().sum()
    result = {
        "note": "Synthetic multipliers applied to real daily readings.",
        "days_flagged_in_untouched_data": {k: round(float(v.sum() / measured), 4) for k, v in untouched.items()},
        "detection_rate_by_multiplier": {},
    }
    scores = detector.rolling_scores(series)
    # Disturb ordinary days only, so a hit is due to the disturbance.
    ordinary = scores.index[(scores["z"].abs() < 1) & scores["z"].notna()]
    for factor in FACTORS:
        hits = {name: [] for name in untouched}
        for _ in range(RUNS):
            days = rng.choice(ordinary, PER_RUN, replace=False)
            changed = series.copy()
            changed.loc[days] *= factor
            for name, flag in flags(changed).items():
                hits[name].append(flag.loc[days].mean())
        result["detection_rate_by_multiplier"][str(factor)] = {k: round(float(np.mean(v)), 3) for k, v in hits.items()}
    path = config.MODEL_DIR / "anomaly_evaluation.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
