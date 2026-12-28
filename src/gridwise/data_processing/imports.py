"""Read and check CSV files uploaded by the user."""

import io
from dataclasses import dataclass, field

import pandas as pd

from gridwise.config import MAX_CSV_ROWS, MAX_UPLOAD_MB
from gridwise.data_processing import bills as bill_table

ALIASES = {
    "period_start": ["period_start", "start_date", "from", "from_date", "billing_start"],
    "period_end": ["period_end", "end_date", "to", "to_date", "billing_end"],
    "month": ["month", "billing_month"],
    "date": ["date", "reading_date", "day"],
    "units_kwh": ["units_kwh", "units", "kwh", "consumption", "units_consumed", "consumption_kwh", "usage"],
    "meter_reading": ["meter_reading", "reading", "cumulative_reading"],
    "bill_amount": ["bill_amount", "amount", "total_amount", "bill"],
    "fixed_charges": ["fixed_charges", "fixed_charge"],
    "energy_charges": ["energy_charges", "energy_charge"],
    "other_charges": ["other_charges", "other_charge"],
    "due_date": ["due_date"],
}
DATE_FORMATS = [
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y", "%d-%b-%Y", "%d %B %Y",
    "%Y/%m/%d", "%d/%m/%y", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y",
]
MONTH_FORMATS = ["%Y-%m", "%b %Y", "%B %Y", "%b-%Y", "%b-%y", "%m/%Y", "%Y-%m-%d"]


class CsvError(ValueError):
    """The file cannot be used. The message is shown to the user."""


@dataclass
class Imported:
    kind: str  # "bills" or "daily"
    bills: pd.DataFrame
    daily: pd.Series | None = None
    notes: list[str] = field(default_factory=list)


def _rename(frame: pd.DataFrame) -> pd.DataFrame:
    tidy = {c: str(c).strip().lower().replace(" ", "_").replace("(", "").replace(")", "") for c in frame.columns}
    frame = frame.rename(columns=tidy)
    lookup = {alias: name for name, aliases in ALIASES.items() for alias in aliases}
    renamed = frame.rename(columns={c: lookup[c] for c in frame.columns if c in lookup})
    repeated = renamed.columns[renamed.columns.duplicated()].unique()
    if len(repeated):
        raise CsvError(f"More than one column looks like {', '.join(repeated)}. Keep one.")
    return renamed


def parse_dates(column: pd.Series, formats: list[str] = DATE_FORMATS) -> pd.Series:
    """Parse with one format for the whole column, trying day-first before month-first.

    Row-by-row guessing can read 03/04 as April in one row and March in the next.
    """
    text = column.astype("string").str.strip().replace("", pd.NA)
    if text.isna().all():
        raise CsvError(f"The {column.name} column is empty.")
    for pattern in formats:
        parsed = pd.to_datetime(text, format=pattern, errors="coerce")
        if (parsed.notna() | text.isna()).all():
            return parsed
    parsed = pd.to_datetime(text, format=formats[0], errors="coerce")
    bad = text[parsed.isna() & text.notna()].iloc[0]
    raise CsvError(f"Could not read the dates in {column.name}, for example '{bad}'. Use YYYY-MM-DD throughout.")


def _numbers(frame: pd.DataFrame, column: str) -> pd.Series:
    text = frame[column].astype("string").str.replace(",", "", regex=False).str.strip().replace("", pd.NA)
    values = pd.to_numeric(text, errors="coerce")
    bad = values.isna() & text.notna()
    if bad.any():
        raise CsvError(f"{column} has a value that is not a number: '{text[bad].iloc[0]}' on row {bad.idxmax() + 2}.")
    if (values < 0).any():
        raise CsvError(f"{column} is negative on row {(values < 0).idxmax() + 2}. Correct it and upload again.")
    return values.astype("float64")


def _drop_incomplete(frame: pd.DataFrame, needed: list[str], notes: list[str]) -> pd.DataFrame:
    missing = frame[needed].isna().any(axis=1)
    if missing.any():
        notes.append(f"Left out {int(missing.sum())} rows with a missing date or reading. Nothing was filled in for them.")
    frame = frame[~missing]
    repeats = frame.duplicated()
    if repeats.any():
        notes.append(f"Removed {int(repeats.sum())} exact duplicate rows.")
    frame = frame[~repeats]
    if frame.empty:
        raise CsvError("No complete rows are left after removing blanks.")
    return frame


def _read_bills(frame: pd.DataFrame, notes: list[str]) -> Imported:
    table = pd.DataFrame(index=frame.index)
    if "month" in frame and "period_start" not in frame:
        table["period_start"] = parse_dates(frame["month"], MONTH_FORMATS)
        table["period_end"] = table["period_start"] + pd.offsets.MonthEnd(0)
        notes.append("Only months were given, so each period is taken as the full calendar month.")
    else:
        table["period_start"] = parse_dates(frame["period_start"])
        table["period_end"] = parse_dates(frame["period_end"])
    for column in ["units_kwh", *bill_table.AMOUNTS]:
        if column in frame:
            table[column] = _numbers(frame, column)
    if "due_date" in frame and frame["due_date"].notna().any():
        table["due_date"] = parse_dates(frame["due_date"])
    table = _drop_incomplete(table, ["period_start", "period_end", "units_kwh"], notes)
    bills = bill_table.empty()
    for row_number, record in table.sort_values("period_start").iterrows():
        try:
            bills = bill_table.add_bill(bills, {**record.to_dict(), "source": "CSV upload"})
        except bill_table.BillError as error:
            raise CsvError(f"Row {row_number + 2}: {error}") from error
    return Imported("bills", bills, notes=notes)


def _read_daily(frame: pd.DataFrame, notes: list[str]) -> Imported:
    value = "units_kwh" if "units_kwh" in frame else "meter_reading"
    table = pd.DataFrame({"date": parse_dates(frame["date"]).dt.normalize(), value: _numbers(frame, value)})
    table = _drop_incomplete(table, ["date", value], notes)
    repeated = table["date"].duplicated(keep=False)
    if repeated.any():
        raise CsvError(f"{table.loc[repeated, 'date'].iloc[0]:%d %b %Y} appears more than once with different values.")
    series = table.set_index("date")[value].sort_index()
    if value == "meter_reading":
        if len(series) < 2:
            raise CsvError("Meter readings need at least two dates to work out consumption.")
        used, gaps = series.diff(), series.index.to_series().diff().dt.days
        if (used < 0).any():
            raise CsvError(f"The meter reading goes down on {used[used < 0].index[0]:%d %b %Y}. Check for a typing error or a meter change.")
        if (gaps.dropna() > 1).any():
            return _bills_from_readings(series, used, notes)
        series = used.iloc[1:]
        notes.append("Consumption was worked out from the difference between meter readings.")
    if len(series) > 1 and series.index.to_series().diff().dt.days.median() > 7:
        raise CsvError("These readings are more than a week apart. Use period_start and period_end columns for bills.")
    series = series.asfreq("D").rename("units_kwh")
    gaps = int(series.isna().sum())
    if gaps:
        notes.append(f"{gaps} days have no reading. They are left as gaps.")
    bills = bill_table.from_daily(series, "Daily readings")
    if bills.empty:
        notes.append("No calendar month has at least 75% of its days, so monthly pages stay empty for now.")
    return Imported("daily", bills, series, notes)


def _bills_from_readings(series: pd.Series, used: pd.Series, notes: list[str]) -> Imported:
    """Irregular meter readings: the time between two readings becomes one period."""
    table = pd.DataFrame(
        {
            "period_start": series.index[:-1],
            "period_end": series.index[1:] - pd.Timedelta(days=1),
            "units_kwh": used.iloc[1:].to_numpy(),
            "source": "Meter readings",
        }
    )
    notes.append("Each gap between two meter readings is treated as one billing period.")
    return Imported("bills", bill_table.finalise(table), notes=notes)


def read_csv(content: bytes) -> Imported:
    if not content.strip():
        raise CsvError("The file is empty.")
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise CsvError(f"The file is larger than {MAX_UPLOAD_MB} MB.")
    try:
        frame = pd.read_csv(io.BytesIO(content), dtype="string", nrows=MAX_CSV_ROWS + 1, encoding="utf-8-sig")
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise CsvError("This does not look like a CSV file. Save it as CSV (UTF-8) and try again.") from error
    if len(frame) > MAX_CSV_ROWS:
        raise CsvError(f"The file has more than {MAX_CSV_ROWS:,} rows.")
    if frame.empty:
        raise CsvError("The file has column names but no rows.")
    given = ", ".join(map(str, frame.columns[:12]))
    frame = _rename(frame)
    columns, notes = set(frame.columns), []
    if "units_kwh" in columns and ({"period_start", "period_end"} <= columns or "month" in columns):
        return _read_bills(frame, notes)
    if "date" in columns and columns & {"units_kwh", "meter_reading"}:
        return _read_daily(frame, notes)
    raise CsvError(
        "Some needed columns are missing. Use one of these sets: period_start, period_end, units_kwh; "
        f"or month, units_kwh; or date, units_kwh; or date, meter_reading. Your file has: {given}."
    )
