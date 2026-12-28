"""Compare billing periods on daily use, so that length differences do not mislead."""

from dataclasses import dataclass

import pandas as pd


@dataclass
class Comparison:
    label: str
    current: pd.Series
    other: pd.Series

    @property
    def unit_change(self) -> float:
        return float(self.current["units_kwh"] - self.other["units_kwh"])

    @property
    def per_day_change(self) -> float:
        return float(self.current["kwh_per_day"] - self.other["kwh_per_day"])

    @property
    def percent_change(self) -> float | None:
        base = self.other["kwh_per_day"]
        return float(self.current["kwh_per_day"] / base - 1) if base > 0 else None

    @property
    def lengths_differ(self) -> bool:
        return self.current["days"] != self.other["days"]


def previous_period(bills: pd.DataFrame, i: int = -1) -> Comparison | None:
    i = i % len(bills) if len(bills) else 0
    return Comparison("Previous bill", bills.iloc[i], bills.iloc[i - 1]) if i >= 1 else None


def year_earlier(bills: pd.DataFrame, i: int = -1) -> Comparison | None:
    if bills.empty:
        return None
    i = i % len(bills)
    wanted = bills["period_start"].iloc[i] - pd.DateOffset(years=1)
    distance = (bills["period_start"].iloc[:i] - wanted).abs().dt.days
    if distance.empty or distance.min() > 16:
        return None
    return Comparison("Same period last year", bills.iloc[i], bills.loc[distance.idxmin()])


def extremes(bills: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """Highest and lowest periods by daily use."""
    return bills.loc[bills["kwh_per_day"].idxmax()], bills.loc[bills["kwh_per_day"].idxmin()]


def average_per_day(bills: pd.DataFrame) -> float:
    """Total units over total days, so long periods count for more."""
    return float(bills["units_kwh"].sum() / bills["days"].sum())
