"""Estimate appliance consumption from rated power and hours of use."""

import pandas as pd

COLUMNS = ["Appliance", "Watts", "Quantity", "Hours per day", "Days per month"]
LIMITS = {"Watts": (1, 20_000), "Quantity": (1, 200), "Hours per day": (0, 24), "Days per month": (0, 31)}


class ApplianceError(ValueError):
    """An appliance entry is not usable. The message is shown to the user."""


def energy_kwh(watts: float, quantity: float, hours: float, days: float) -> float:
    return watts * quantity * hours * days / 1000


def validate(row: dict) -> None:
    name = str(row.get("Appliance") or "").strip()
    if not name:
        raise ApplianceError("Every appliance needs a name.")
    for column, (low, high) in LIMITS.items():
        value = row.get(column)
        if value is None or pd.isna(value):
            raise ApplianceError(f"{name}: enter {column.lower()}.")
        if not low <= float(value) <= high:
            raise ApplianceError(f"{name}: {column.lower()} must be between {low} and {high}.")


def estimate(table: pd.DataFrame) -> pd.DataFrame:
    """Add monthly kWh and each appliance's share, largest first."""
    for row in table.to_dict("records"):
        validate(row)
    result = table.copy()
    result["kWh per month"] = [
        energy_kwh(r["Watts"], r["Quantity"], r["Hours per day"], r["Days per month"])
        for r in table.to_dict("records")
    ]
    total = result["kWh per month"].sum()
    result["Share"] = result["kWh per month"] / total if total else 0.0
    return result.sort_values("kWh per month", ascending=False).reset_index(drop=True)
