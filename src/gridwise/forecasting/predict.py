"""Forecast the next billing period from a customer's own bills."""

import json
from dataclasses import dataclass, field
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from gridwise.config import MODEL_DIR
from gridwise.feature_engineering.monthly import SEASONAL, features_from_history

MONTH = 30.44
MONTHLY_RANGE = (24, 38)
SLOT_TOLERANCE_DAYS = 16
MIN_OWN_ERRORS = 6


class NotEnoughHistory(ValueError):
    """Raised when the history cannot support a forecast."""


@dataclass
class Forecast:
    period_start: pd.Timestamp
    period_end: pd.Timestamp
    units: float
    low: float
    high: float
    per_day: float
    method: str
    reason: str
    range_basis: str
    own_errors: list[float] = field(default_factory=list)


@lru_cache(maxsize=1)
def load_artifacts():
    model = joblib.load(MODEL_DIR / "seasonal_model.joblib")
    details = json.loads((MODEL_DIR / "model_details.json").read_text())
    return model, details


def align_history(bills: pd.DataFrame, target_middle: pd.Timestamp, slots: int = 13) -> np.ndarray:
    """Place bills on a monthly grid ending one month before the target.

    Working from dates rather than row positions means a missing bill leaves a gap
    instead of silently shifting "same month last year" by a month.
    """
    middles = bills["period_start"] + (bills["period_end"] - bills["period_start"]) / 2
    per_day = bills["kwh_per_day"].to_numpy(dtype=float)
    history = np.full(slots, np.nan)
    for back in range(1, slots + 1):
        wanted = target_middle - pd.Timedelta(days=back * MONTH)
        distance = (middles - wanted).abs().dt.total_seconds().to_numpy() / 86400
        nearest = int(np.argmin(distance))
        if distance[nearest] <= SLOT_TOLERANCE_DAYS:
            history[slots - back] = per_day[nearest]
    return history


def _predict_per_day(bills: pd.DataFrame, start: pd.Timestamp, days: int) -> tuple[float, str]:
    """Return average daily use and the method key ('seasonal' or 'recent')."""
    lengths = bills["days"].tail(13)
    is_monthly = lengths.between(*MONTHLY_RANGE).all()
    if is_monthly and len(bills) >= 13:
        history = align_history(bills, start + pd.Timedelta(days=(days - 1) / 2))
        if np.all(np.isfinite(history[-3:])) and np.all(history[-3:] > 0):
            row = features_from_history(history)
            if np.isfinite(row["last_year_level"]):
                model, _ = load_artifacts()
                change = float(model.predict(pd.DataFrame([row])[SEASONAL])[0])
                return row["level"] * float(np.exp(change)), "seasonal"
    return float(bills["kwh_per_day"].iloc[-1]), "recent"


def own_backtest(bills: pd.DataFrame) -> dict[str, list[float]]:
    """Log errors from forecasting each past bill using only the bills before it."""
    errors: dict[str, list[float]] = {"seasonal": [], "recent": []}
    for i in range(3, len(bills)):
        actual = bills["kwh_per_day"].iloc[i]
        past = bills.iloc[:i]
        if actual <= 0 or past["kwh_per_day"].iloc[-1] <= 0:
            continue
        predicted, method = _predict_per_day(past, bills["period_start"].iloc[i], int(bills["days"].iloc[i]))
        errors[method].append(float(np.log(actual / predicted)))
    return errors


def forecast_next(bills: pd.DataFrame) -> Forecast:
    """Forecast the period after the latest bill.

    `bills` is the canonical table from `data_processing.bills`, oldest first.
    """
    if len(bills) < 3:
        raise NotEnoughHistory(
            f"A forecast needs at least 3 bills and you have {len(bills)}. "
            "With fewer, there is no way to tell a normal month from an unusual one."
        )
    if bills["kwh_per_day"].iloc[-1] <= 0:
        raise NotEnoughHistory("The latest bill shows no consumption, so there is nothing to project from.")

    days = int(round(bills["days"].tail(6).median()))
    start = bills["period_end"].iloc[-1] + pd.Timedelta(days=1)
    end = start + pd.Timedelta(days=days - 1)
    if start.day == 1 and MONTHLY_RANGE[0] <= days <= MONTHLY_RANGE[1]:
        end = start + pd.offsets.MonthEnd(0)  # Bills follow calendar months.
        days = end.day
    per_day, method = _predict_per_day(bills, start, days)

    _, details = load_artifacts()
    spread = details["interval_log_halfwidth"][method]
    basis = "typical errors on the training customers"
    own = own_backtest(bills)[method]
    if len(own) >= MIN_OWN_ERRORS:
        own_spread = float(np.quantile(np.abs(own), 0.8))
        if own_spread > spread:
            spread, basis = own_spread, "how far past forecasts would have missed on your own bills"

    if method == "seasonal":
        name = details["selected"]["seasonal"]
        reason = "You have over a year of monthly bills, so the forecast can use the same month last year."
    else:
        name = "Same daily use as the last bill"
        reason = (
            "Without a full year of regular monthly bills, no trained model beat simply "
            "carrying the last bill's daily use forward."
        )
    units = per_day * days
    return Forecast(
        start, end, units, units * float(np.exp(-spread)), units * float(np.exp(spread)),
        per_day, name, reason, basis, own,
    )
