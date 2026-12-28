"""Session data. Everything a user enters lives here and nowhere else.

User data must never go through st.cache_data, which is shared between visitors.
Only the public sample dataset is cached.
"""

import pandas as pd
import streamlit as st

from gridwise import config
from gridwise.anomaly_detection.billing import find_unusual_bills
from gridwise.bill_analysis import appliances as appliance_tools
from gridwise.bill_analysis.tariff import Tariff, estimate_bill
from gridwise.data_processing import bills as bill_table

CURRENCIES = {"₹ Rupee": "₹", "$ Dollar": "$", "€ Euro": "€", "£ Pound": "£"}
SAMPLE_SOURCE = "Sample household"


def _blank_appliances() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Appliance": pd.Series(dtype="str"),
            **{c: pd.Series(dtype="float") for c in appliance_tools.COLUMNS[1:]},
        }
    )


def initialise() -> None:
    defaults = {
        "bills": bill_table.empty,
        "daily": lambda: None,
        "tariff": lambda: None,
        "appliances": _blank_appliances,
        "draft": lambda: None,
        "draft_number": lambda: 0,
        "currency": lambda: "₹ Rupee",
        "flash": lambda: None,
    }
    for key, make in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = make()


def clear_all() -> None:
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    initialise()


def bills() -> pd.DataFrame:
    return st.session_state["bills"]


def daily() -> pd.Series | None:
    return st.session_state["daily"]


def tariff() -> Tariff | None:
    return st.session_state["tariff"]


def is_sample() -> bool:
    return bool((bills()["source"] == SAMPLE_SOURCE).any())


def drop_sample() -> None:
    """The sample and the user's own data are never mixed."""
    if is_sample():
        st.session_state["bills"], st.session_state["daily"] = bill_table.empty(), None


@st.cache_data(show_spinner=False)
def _sample_daily() -> pd.Series:
    frame = pd.read_csv(config.HOUSEHOLD_DAILY, parse_dates=["date"], index_col="date")
    return frame["units_kwh"].loc[: frame["units_kwh"].last_valid_index()]


def sample_bills() -> pd.DataFrame:
    return bill_table.from_daily(_sample_daily(), SAMPLE_SOURCE)


def load_sample() -> None:
    st.session_state["daily"] = _sample_daily().copy()
    st.session_state["bills"] = sample_bills()


def findings():
    return find_unusual_bills(bills())


def money(value: float, places: int = 0) -> str:
    return f"{CURRENCIES[st.session_state['currency']]}{value:,.{places}f}"


def pdf_money(value: float, places: int = 0) -> str:
    """The report font has no rupee sign."""
    return money(value, places).replace("₹", "Rs ")


def estimate_cost(units: float, days: int) -> tuple[float, str] | None:
    """Cost from the user's tariff, or failing that from their latest bill's rate."""
    if tariff():
        return estimate_bill(units, tariff(), days).total, "your tariff"
    paid = bills()[(bills()["bill_amount"] > 0) & (bills()["units_kwh"] > 0)]
    if paid.empty:
        return None
    last = paid.iloc[-1]
    return units * last["bill_amount"] / last["units_kwh"], "the average cost per unit on your latest bill"
