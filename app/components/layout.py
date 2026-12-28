"""Shared page furniture: styles, sidebar, meter readout and empty states."""

import streamlit as st
from utils import state

STYLES = """
<style>
.block-container {max-width: 1080px; padding-top: 3.2rem; padding-bottom: 4rem;}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {max-width: 68ch;}
[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums; font-weight: 600;}
.meter {display: inline-flex; align-items: center; gap: 3px; background: #B9C6C7; border: 1px solid #93A5A8;
        padding: 9px 12px; border-radius: 6px; max-width: 100%;}
.meter span {display: inline-block; width: 1.05em; text-align: center; background: #16323E; color: #fff;
        font-size: clamp(1.7rem, 6vw, 2.9rem); font-weight: 600; line-height: 1.35; border-radius: 2px;
        font-variant-numeric: tabular-nums;}
.meter span.tenth {background: #A62B1F; margin-left: 5px;}
.meter em {font-style: normal; font-weight: 600; margin-left: 9px; font-size: 1.15rem; color: #16323E;}
[data-testid="stMain"] [data-testid="stPageLink"] p {color: #1F6F9E; text-decoration: underline; text-underline-offset: 3px;}
.meter-note {margin: .5rem 0 1.4rem; max-width: 62ch;}
</style>
"""


def apply_styles() -> None:
    st.html(STYLES)


def meter(units: float, note: str) -> None:
    """Show units the way a mechanical meter does: black drums, with tenths in red."""
    text = f"{units:07.1f}"
    whole, tenth = text.split(".")
    drums = "".join(f"<span>{digit}</span>" for digit in whole)
    st.html(
        f'<div class="meter" role="img" aria-label="{units:,.1f} kilowatt hours">{drums}'
        f'<span class="tenth">{tenth}</span><em>kWh</em></div><p class="meter-note">{note}</p>'
    )


def sidebar() -> None:
    with st.sidebar:
        bills = state.bills()
        if bills.empty:
            st.write("No bills added yet.")
        elif state.is_sample():
            st.write(f"Showing the sample household, {len(bills)} months.")
        else:
            st.write(f"{len(bills)} {'bill' if len(bills) == 1 else 'bills'} in this session.")
        # Widget keys are dropped when a page switch skips the widget, so the choice is kept separately.
        options = list(state.CURRENCIES)
        st.session_state["currency"] = st.selectbox("Currency", options, index=options.index(st.session_state["currency"]))
        if not bills.empty or state.tariff() or len(st.session_state["appliances"]):
            st.button("Clear my data", on_click=state.clear_all, help="Removes bills, readings, appliances and tariff from this session.")
        st.caption("Your data stays in this browser session and is gone when it ends. Download it to keep it.")


def flash(message: str) -> None:
    """Keep a confirmation across the rerun that follows a save."""
    st.session_state["flash"] = message


def show_flash() -> None:
    if st.session_state.get("flash"):
        st.success(st.session_state["flash"])
        st.session_state["flash"] = None


def sample_notice() -> None:
    if state.is_sample():
        st.info(
            "You are looking at a real house near Paris, measured from 2006 to 2010. It is not your data. "
            "The dataset has no bill amounts, so costs appear only as estimates if you set a tariff."
        )


def need_bills(minimum: int, purpose: str) -> bool:
    """Explain what is missing and offer the next step. Returns True when there is enough."""
    have = len(state.bills())
    if have >= minimum:
        return True
    if have:
        st.info(f"You have {have} {'bill' if have == 1 else 'bills'}. Add {minimum - have} more {purpose}.")
    else:
        st.info(f"Add {'a bill' if minimum == 1 else f'at least {minimum} bills'} {purpose}.")
    left, right = st.columns(2)
    if left.button("Add bills or readings", type="primary", width="stretch"):
        st.switch_page("pages/bill_analyzer.py")
    if not have:
        right.button("Explore a sample household", on_click=state.load_sample, width="stretch")
    return False
