"""The canonical bill table used throughout the app.

One row per billing period, oldest first. `kwh_per_day` is what gets compared,
because billing periods differ in length.
"""

import pandas as pd

INPUT_COLUMNS = [
    "period_start",
    "period_end",
    "units_kwh",
    "bill_amount",
    "fixed_charges",
    "energy_charges",
    "other_charges",
    "due_date",
    "source",
]
AMOUNTS = ["bill_amount", "fixed_charges", "energy_charges", "other_charges"]
DATES = ["period_start", "period_end", "due_date"]
MAX_PERIOD_DAYS = 200


class BillError(ValueError):
    """A bill cannot be accepted. The message is shown to the user."""


def empty() -> pd.DataFrame:
    return finalise(pd.DataFrame(columns=INPUT_COLUMNS))


def finalise(frame: pd.DataFrame) -> pd.DataFrame:
    """Set types, sort, and derive days and daily use."""
    frame = frame.reindex(columns=INPUT_COLUMNS).copy()
    for column in DATES:
        frame[column] = pd.to_datetime(frame[column]).astype("datetime64[ns]")
    for column in ["units_kwh", *AMOUNTS]:
        frame[column] = pd.to_numeric(frame[column]).astype("float64")
    frame = frame.sort_values("period_start").reset_index(drop=True)
    frame["days"] = (frame["period_end"] - frame["period_start"]).dt.days + 1
    frame["kwh_per_day"] = frame["units_kwh"] / frame["days"]
    return frame


def validate_bill(start, end, units, amount=None) -> None:
    if pd.isna(start) or pd.isna(end):
        raise BillError("Enter both the start and end date of the billing period.")
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    if end < start:
        raise BillError("The billing period ends before it starts.")
    if (end - start).days + 1 > MAX_PERIOD_DAYS:
        raise BillError(f"The billing period is longer than {MAX_PERIOD_DAYS} days. Check the dates.")
    if units is None or pd.isna(units):
        raise BillError("Enter the units consumed.")
    if units < 0:
        raise BillError("Units consumed cannot be negative.")
    if amount is not None and not pd.isna(amount) and amount < 0:
        raise BillError("The bill amount cannot be negative.")


def add_bill(bills: pd.DataFrame, record: dict) -> pd.DataFrame:
    """Return a new table with the bill added. Overlapping periods are rejected."""
    validate_bill(
        record.get("period_start"), record.get("period_end"), record.get("units_kwh"), record.get("bill_amount")
    )
    start, end = pd.Timestamp(record["period_start"]), pd.Timestamp(record["period_end"])
    clash = bills[(bills["period_start"] <= end) & (bills["period_end"] >= start)]
    # Many bills print the same meter-reading date as both one end and the next start.
    clash = clash[~((clash["period_end"] == start) | (clash["period_start"] == end))]
    if not clash.empty:
        other = clash.iloc[0]
        raise BillError(
            f"This period overlaps a bill you already have "
            f"({other['period_start']:%d %b %Y} to {other['period_end']:%d %b %Y}). Remove that one first."
        )
    row = pd.DataFrame([{column: record.get(column) for column in INPUT_COLUMNS}])
    existing = bills[INPUT_COLUMNS]
    combined = row if existing.empty else pd.concat([existing.astype(object), row.astype(object)])
    return finalise(combined)


def from_daily(daily: pd.Series, source: str, min_coverage: float = 0.75) -> pd.DataFrame:
    """Group daily readings into calendar months.

    Months with under 75% of days measured are left out. Otherwise the total is the
    average of the measured days times the days in the month.
    """
    grouped = daily.dropna().resample("MS")
    months = pd.DataFrame({"mean": grouped.mean(), "count": grouped.count()})
    length = months.index.days_in_month
    months = months.assign(length=length)[months["count"].to_numpy() / length >= min_coverage]
    return finalise(
        pd.DataFrame(
            {
                "period_start": months.index,
                "period_end": months.index + pd.to_timedelta(months["length"].to_numpy() - 1, unit="D"),
                "units_kwh": (months["mean"] * months["length"]).round(2).to_numpy(),
                "source": source,
            }
        )
    )
