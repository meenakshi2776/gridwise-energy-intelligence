"""Prepare the UCI single-household dataset (minute-level readings, 2006-2010)."""

from pathlib import Path

import numpy as np
import pandas as pd

MIN_DAY_COVERAGE = 0.90
MINUTES_PER_DAY = 1440


def load_minutes(path: Path) -> pd.DataFrame:
    """Read the raw file. '?' and empty fields are both treated as missing."""
    frame = pd.read_csv(path, sep=";", na_values=["?", ""], low_memory=False)
    frame.index = pd.to_datetime(
        frame.pop("Date") + " " + frame.pop("Time"), format="%d/%m/%Y %H:%M:%S"
    )
    frame.index.name = "timestamp"
    return frame.astype("float64").sort_index()


def to_daily(minutes: pd.DataFrame) -> pd.DataFrame:
    """Daily energy in kWh.

    Mean power (kW) x 24 h is used rather than a plain sum so that a few missing
    minutes do not lower the total. Days with under 90% coverage are left missing.
    """
    power = minutes["Global_active_power"]
    coverage = power.resample("D").count() / MINUTES_PER_DAY
    daily = pd.DataFrame({"units_kwh": power.resample("D").mean() * 24, "coverage": coverage})
    for column, name in {
        "Sub_metering_1": "kitchen_kwh",
        "Sub_metering_2": "laundry_kwh",
        "Sub_metering_3": "water_heater_ac_kwh",
    }.items():
        daily[name] = minutes[column].resample("D").mean() * MINUTES_PER_DAY / 1000
    daily.loc[coverage < MIN_DAY_COVERAGE, daily.columns != "coverage"] = np.nan
    daily.index.name = "date"
    return daily


def hourly_profile(minutes: pd.DataFrame) -> pd.DataFrame:
    """Average kWh used in each hour of the day, split by weekday and weekend."""
    hourly = minutes["Global_active_power"].resample("h").mean().dropna()
    is_weekend = np.where(hourly.index.dayofweek >= 5, "weekend", "weekday")
    profile = hourly.groupby([hourly.index.hour, is_weekend]).mean().unstack()
    profile.index.name = "hour"
    return profile


def daily_to_monthly(daily: pd.DataFrame, min_coverage: float = 0.75) -> pd.DataFrame:
    """Calendar months with their average daily use, from the days that were measured."""
    grouped = daily["units_kwh"].resample("MS")
    days_in_month = grouped.size().index.days_in_month
    monthly = pd.DataFrame({"kwh_per_day": grouped.mean(), "days_measured": grouped.count()})
    monthly["days"] = days_in_month
    monthly["coverage"] = monthly["days_measured"] / monthly["days"]
    monthly = monthly[monthly["coverage"] >= min_coverage].copy()
    monthly["units_kwh"] = monthly["kwh_per_day"] * monthly["days"]
    monthly.index.name = "month"
    return monthly
