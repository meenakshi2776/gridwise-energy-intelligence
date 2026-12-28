import numpy as np
import pandas as pd
import pytest

from gridwise.data_processing import bills as bill_table


def make_bills(per_day, start="2024-01-01", amounts=None):
    """Consecutive calendar-month bills with the given daily use."""
    starts = pd.date_range(start, periods=len(per_day), freq="MS")
    return bill_table.finalise(pd.DataFrame({
        "period_start": starts,
        "period_end": starts + pd.offsets.MonthEnd(0),
        "units_kwh": np.asarray(per_day, dtype=float) * starts.days_in_month,
        "bill_amount": amounts if amounts is not None else np.nan,
        "source": "test",
    }))


@pytest.fixture
def daily():
    index = pd.date_range("2025-01-01", periods=200, freq="D", name="date")
    noise = np.random.default_rng(0).normal(0, 0.5, 200)
    return pd.Series(10 + 2 * (index.dayofweek >= 5) + noise, index, name="units_kwh")
