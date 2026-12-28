"""Flag billing periods that do not fit the customer's own history."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

MIN_BILLS = 4
Z_MIN_PAST_BILLS = 5
Z_LIMIT = 3.0
STEP_LIMIT = 0.40
YEAR_LIMIT = 0.35
SEASONAL_MATCH = 0.20
IQR_MIN_BILLS = 8


@dataclass
class Finding:
    when: str
    start: pd.Timestamp
    direction: str
    value: float
    typical: float
    what_changed: str
    how_unusual: str
    why_flagged: list[str]
    investigate: list[str]


def robust_z(value: float, history: np.ndarray) -> float:
    """Distance from the median in robust standard deviations.

    The spread is floored at 5% of the median so that a very steady history does
    not turn a trivial change into an alarm.
    """
    median = np.median(history)
    mad = np.median(np.abs(history - median)) * 1.4826
    return float((value - median) / max(mad, 0.05 * abs(median), 1e-9))


def _year_earlier(bills: pd.DataFrame, i: int):
    middle = bills["period_start"].iloc[i] - pd.Timedelta(days=365)
    distance = (bills["period_start"].iloc[:i] - middle).abs().dt.days
    if distance.empty or distance.min() > 16:
        return None
    return bills.loc[distance.idxmin()]


CHECK_HIGH = [
    "Compare the meter readings on the bill with the meter itself.",
    "Check whether the reading was marked estimated or provisional.",
    "Think back to new appliances, guests, or longer heating or cooling hours in this period.",
]
CHECK_LOW = [
    "Check whether the home or shop was empty for part of this period.",
    "Check whether the reading was estimated. A low estimate is often corrected on a later bill.",
]


def find_unusual_bills(bills: pd.DataFrame) -> list[Finding]:
    """Test each bill against the bills that came before it."""
    if len(bills) < MIN_BILLS:
        return []
    findings = []
    flagged = set()
    use = bills["kwh_per_day"].to_numpy(dtype=float)
    for i in range(MIN_BILLS - 1, len(bills)):
        past, value = use[:i], use[i]
        median, previous = float(np.median(past)), use[i - 1]
        reasons: list[str] = []

        z = robust_z(value, past)
        if len(past) >= Z_MIN_PAST_BILLS and abs(z) >= Z_LIMIT:
            reasons.append(f"It is {abs(z):.1f} typical deviations from the median of your earlier bills.")
        if len(past) >= IQR_MIN_BILLS:
            q1, q3 = np.percentile(past, [25, 75])
            reach = 1.5 * (q3 - q1)
            if value > q3 + reach or value < q1 - reach:
                reasons.append("It falls outside the interquartile range fence of your earlier bills.")
        step = value / previous - 1 if previous > 0 else 0.0
        if abs(step) >= STEP_LIMIT:
            reasons.append(f"Daily use moved {step:+.0%} from the bill before.")

        earlier = _year_earlier(bills, i)
        year_change = None
        if earlier is not None and earlier["kwh_per_day"] > 0:
            year_change = value / earlier["kwh_per_day"] - 1
            if abs(year_change) <= SEASONAL_MATCH:
                continue  # Same as this time last year: a seasonal swing, not a surprise.
            # Differing from a bill that was itself unusual says nothing about this one.
            if abs(year_change) >= YEAR_LIMIT and earlier["period_start"] not in flagged:
                reasons.append(f"Daily use is {year_change:+.0%} against the same period a year earlier.")
        if not reasons:
            continue

        if len(past) >= Z_MIN_PAST_BILLS and abs(z) >= Z_LIMIT:
            high = z > 0
        elif abs(step) >= STEP_LIMIT:
            high = step > 0
        elif year_change is not None:
            high = year_change > 0
        else:
            high = value > median
        flagged.add(bills["period_start"].iloc[i])
        rank = int((past < value).sum()) if high else int((past > value).sum())
        start, end = bills["period_start"].iloc[i], bills["period_end"].iloc[i]
        findings.append(
            Finding(
                when=f"{start:%d %b %Y} to {end:%d %b %Y}",
                start=start,
                direction="high" if high else "low",
                value=value,
                typical=median,
                what_changed=f"Average use was {value:.1f} kWh a day. Your earlier bills had a median of {median:.1f}.",
                how_unusual=f"{'Higher' if high else 'Lower'} than {rank} of the {len(past)} bills before it.",
                why_flagged=reasons,
                investigate=CHECK_HIGH if high else CHECK_LOW,
            )
        )
    return findings
