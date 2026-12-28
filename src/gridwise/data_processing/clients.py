"""Prepare the 321-client Portuguese dataset (hourly, 2012-2014)."""

from pathlib import Path

import pandas as pd

FIRST_HOUR = "2012-01-01 00:00"
SPRING_CLOCK_CHANGES = ["2012-03-25 01:00", "2013-03-31 01:00", "2014-03-30 01:00"]


def load_hourly(path: Path) -> pd.DataFrame:
    """Read the file and attach timestamps.

    The file has no dates. Its 26,304 rows match 2012-2014 exactly, and
    `calendar_is_aligned` checks that assumption against the clock changes.
    """
    frame = pd.read_csv(path, header=None)
    frame.index = pd.date_range(FIRST_HOUR, periods=len(frame), freq="h", name="timestamp")
    frame.columns = [f"client_{i:03d}" for i in range(frame.shape[1])]
    return frame


def calendar_is_aligned(hourly: pd.DataFrame) -> bool:
    """UCI records zero for 01:00-02:00 on the spring clock change.

    If the calendar were shifted by even an hour, the rows with the most zeros
    would not be exactly these three.
    """
    zero_share = (hourly == 0).mean(axis=1)
    return set(zero_share.nlargest(3).index) == set(pd.to_datetime(SPRING_CLOCK_CHANGES))


def to_monthly(hourly: pd.DataFrame) -> pd.DataFrame:
    """Long table of average daily use per client and month.

    Leading zero months mean the client had not joined yet and are dropped.
    """
    monthly = hourly.resample("MS").sum()
    per_day = monthly.div(monthly.index.days_in_month, axis=0)
    started = (per_day > 0).cumsum() > 0
    long = per_day.where(started).rename_axis(index="month", columns="client")
    return long.stack().dropna().rename("use_per_day").reset_index().sort_values(["client", "month"])
