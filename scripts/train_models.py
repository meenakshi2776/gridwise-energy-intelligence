"""Compare the forecasters, pick one per task, and save the model and all results.

Order of work: rolling-origin validation -> choose -> one look at the test months ->
check on a household from another dataset -> refit on everything and save.
"""

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gridwise import config
from gridwise.data_processing import bills as bill_table
from gridwise.evaluation import backtest, metrics
from gridwise.feature_engineering.monthly import FEATURE_SETS, SEASONAL, build_training_table
from gridwise.forecasting import predict, selection
from gridwise.forecasting.models import learned_models

VALIDATION = pd.date_range("2014-01-01", "2014-06-01", freq="MS")
TEST_START = pd.Timestamp("2014-07-01")
DAILY_VALIDATION = ("2009-05-31", "2009-06-01", "2009-11-30")
DAILY_TEST = ("2009-11-30", "2009-12-01", "2010-11-26")


def tidy(scores: pd.DataFrame) -> dict:
    return json.loads(scores.round(4).to_json(orient="index"))


def log_errors(table: pd.DataFrame, predicted: np.ndarray) -> np.ndarray:
    return np.log(table["actual"].to_numpy() / predicted)


def client_experiment(table: pd.DataFrame, key: str) -> tuple[dict, str, float]:
    features = FEATURE_SETS[key]
    folds, forecasts = backtest.rolling_origin(table, features, VALIDATION)
    if key == "recent":
        forecasts.pop("Same month last year")
    validation = backtest.score_all(folds, forecasts)
    chosen = selection.choose(validation)
    halfwidth = float(np.quantile(np.abs(log_errors(folds, forecasts[chosen])), 0.8))

    train, test = table[table["month"] < TEST_START], table[table["month"] >= TEST_START]
    test_forecasts = backtest.holdout(train, test, features)
    if key == "recent":
        test_forecasts.pop("Same month last year")
    scores = backtest.score_all(test, test_forecasts)
    covered = np.abs(log_errors(test, test_forecasts[chosen])) <= halfwidth
    result = {
        "features": features,
        "train_rows": len(train),
        "validation_rows": len(folds),
        "test_rows": len(test),
        "test_clients": int(test["client"].nunique()),
        "validation": tidy(validation),
        "test": tidy(scores),
        "selected": chosen,
        "interval_80_test_coverage": round(float(covered.mean()), 4),
    }
    return result, chosen, halfwidth


def calendar_ablation(table: pd.DataFrame) -> dict:
    """What calendar month would add, had it been safe to use outside Portugal."""
    with_month = table.copy()
    angle = 2 * np.pi * table["month"].dt.month / 12
    with_month["month_sin"], with_month["month_cos"] = np.sin(angle), np.cos(angle)
    folds, forecasts = backtest.rolling_origin(
        with_month, [*SEASONAL, "month_sin", "month_cos"], VALIDATION, include_xgboost=False
    )
    return tidy(backtest.score_all(folds, forecasts).loc[["Linear regression", "Random forest", "Gradient boosting"]])


def household_transfer() -> dict:
    """Run the saved forecaster on the French household, which it never saw."""
    daily = pd.read_csv(config.HOUSEHOLD_DAILY, parse_dates=["date"], index_col="date")["units_kwh"]
    bills = bill_table.from_daily(daily, "UCI 235")
    rows = []
    for i in range(13, len(bills)):
        past, target = bills.iloc[:i], bills.iloc[i]
        if (target["period_start"] - past["period_end"].iloc[-1]).days != 1:
            continue
        per_day, method = predict._predict_per_day(past, target["period_start"], int(target["days"]))
        if method != "seasonal":
            continue
        forecast = predict.forecast_next(past)
        days = target["days"]
        scale = days / ((forecast.period_end - forecast.period_start).days + 1)
        rows.append(
            {
                "month": f"{target['period_start']:%Y-%m}",
                "actual": target["units_kwh"],
                "Model": per_day * days,
                "Naive": past["kwh_per_day"].iloc[-1] * days,
                "Moving average": past["kwh_per_day"].tail(3).mean() * days,
                "low": forecast.low * scale,
                "high": forecast.high * scale,
            }
        )
    frame = pd.DataFrame(rows)
    scores = pd.DataFrame(
        {name: metrics.summary(frame["actual"], frame[name]) for name in ["Naive", "Moving average", "Model"]}
    ).T
    covered = frame["actual"].between(frame["low"], frame["high"]).mean()
    return {
        "months": len(frame),
        "first": frame["month"].iloc[0],
        "last": frame["month"].iloc[-1],
        "scores": tidy(scores),
        "interval_80_coverage": round(float(covered), 4),
        "forecasts": json.loads(frame.round(1).to_json(orient="records")),
    }


def daily_experiment() -> dict:
    daily = pd.read_csv(config.HOUSEHOLD_DAILY, parse_dates=["date"], index_col="date")["units_kwh"]
    _, _, validation = backtest.daily_split_scores(daily, *DAILY_VALIDATION)
    test, _, scores = backtest.daily_split_scores(daily, *DAILY_TEST)
    return {
        "validation": tidy(validation),
        "test": tidy(scores),
        "test_days": len(test),
        "selected": selection.choose(validation),
    }


def main() -> None:
    config.MODEL_DIR.mkdir(exist_ok=True)
    monthly = pd.read_csv(config.CLIENTS_MONTHLY, parse_dates=["month"])
    table = build_training_table(monthly)
    seasonal_table = table.dropna(subset=[*SEASONAL, "same_month_last_year"])
    seasonal_table = seasonal_table[seasonal_table["same_month_last_year"] > 0]

    seasonal, chosen, seasonal_width = client_experiment(seasonal_table, "seasonal")
    recent, recent_chosen, recent_width = client_experiment(table, "recent")
    if chosen not in learned_models():
        raise SystemExit(f"'{chosen}' won the seasonal task. predict.py expects a fitted model.")
    if recent_chosen != "Naive":
        raise SystemExit(f"'{recent_chosen}' won the short-history task. predict.py expects the naive rule.")

    final = learned_models()[chosen].fit(seasonal_table[SEASONAL], seasonal_table["target"])
    joblib.dump(final, config.MODEL_DIR / "seasonal_model.joblib")
    details = {
        "selected": {"seasonal": chosen, "recent": recent_chosen},
        "selection_rule": f"simplest model within {selection.TOLERANCE:.0%} of the best validation MAE",
        "features": SEASONAL,
        "interval_log_halfwidth": {"seasonal": seasonal_width, "recent": recent_width},
        "training_rows": len(seasonal_table),
        "training_clients": int(seasonal_table["client"].nunique()),
        "training_months": [f"{seasonal_table['month'].min():%Y-%m}", f"{seasonal_table['month'].max():%Y-%m}"],
        "scikit_learn": sklearn.__version__,
    }
    (config.MODEL_DIR / "model_details.json").write_text(json.dumps(details, indent=2) + "\n")
    predict.load_artifacts.cache_clear()

    results = {
        "seasonal": seasonal,
        "recent": recent,
        "calendar_month_ablation_validation": calendar_ablation(seasonal_table),
        "household_transfer": household_transfer(),
        "daily": daily_experiment(),
    }
    (config.MODEL_DIR / "evaluation_results.json").write_text(json.dumps(results, indent=2) + "\n")
    for key in ("seasonal", "recent", "daily"):
        print(f"\n{key}: selected {results[key]['selected']}")
        print(pd.DataFrame(results[key]["test"]).T)
    print("\nhousehold transfer", results["household_transfer"]["months"], "months, coverage",
          results["household_transfer"]["interval_80_coverage"])
    print(pd.DataFrame(results["household_transfer"]["scores"]).T)
    print("coverage", seasonal["interval_80_test_coverage"], recent["interval_80_test_coverage"], details["interval_log_halfwidth"])
    print("ablation\n", pd.DataFrame(results["calendar_month_ablation_validation"]).T)


if __name__ == "__main__":
    main()
