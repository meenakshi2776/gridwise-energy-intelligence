import pandas as pd
import streamlit as st
from components.layout import flash, show_flash
from utils import state

from gridwise.bill_analysis.tariff import Slab, Tariff, TariffError, estimate_bill

st.title("Tariff")
st.write(
    "Enter the rates printed on your bill or published by your provider. GridWise has no rates built in, "
    "because they differ by state, provider and connection type, and change over time."
)
show_flash()

saved = state.tariff()
symbol = state.CURRENCIES[st.session_state["currency"]]
is_slab = bool(saved and len(saved.slabs) > 1)
kind = st.segmented_control("Rate type", ["One flat rate", "Slabs"], default="Slabs" if is_slab else "One flat rate", required=True)

if kind == "Slabs":
    st.write("One row per slab, for one month. Leave **Up to** blank on the last row.")
    start = pd.DataFrame(
        [{"Up to (units)": s.upto, "Rate per unit": s.rate} for s in saved.slabs] if is_slab
        else [{"Up to (units)": None, "Rate per unit": None}] * 3,
        columns=["Up to (units)", "Rate per unit"],
    ).astype("float64")
    table = st.data_editor(
        start, num_rows="dynamic", hide_index=True, width="stretch", key="slab_editor",
        column_config={
            "Up to (units)": st.column_config.NumberColumn(min_value=0.0, format="%.0f"),
            "Rate per unit": st.column_config.NumberColumn(min_value=0.0, format="%.2f"),
        },
    )
    telescopic = st.radio(
        "How slabs apply",
        [True, False],
        index=0 if not saved or saved.telescopic else 1,
        format_func=lambda t: "Each slab's rate covers only the units inside it" if t else "One rate covers all units, set by the slab the total falls in",
    )
else:
    rate = st.number_input(f"Rate per unit ({symbol})", 0.0, value=saved.slabs[0].rate if saved and not is_slab else None, format="%.2f")

a, b, c = st.columns(3)
fixed = a.number_input(f"Fixed charge a month ({symbol})", 0.0, value=saved.fixed if saved else 0.0)
other = b.number_input(f"Other charges a month ({symbol})", 0.0, value=saved.other if saved else 0.0, help="Meter rent, customer charges and similar.")
percent = c.number_input("Duty or tax (%)", 0.0, 100.0, value=saved.percent if saved else 0.0, help="Applied to energy and fixed charges.")

if st.button("Save tariff", type="primary"):
    try:
        if kind == "Slabs":
            rows = table.dropna(how="all")
            if rows["Rate per unit"].isna().any():
                raise TariffError("Every slab needs a rate.")
            slabs = tuple(Slab(None if pd.isna(u) else float(u), float(r)) for u, r in rows.to_numpy())
        else:
            if rate is None:
                raise TariffError("Enter the rate per unit.")
            slabs, telescopic = (Slab(None, rate),), True
        st.session_state["tariff"] = Tariff(slabs, fixed, other, percent, telescopic)
    except TariffError as error:
        st.error(str(error))
    else:
        flash("Tariff saved. Cost estimates across GridWise now use it.")
        st.rerun()

if saved:
    st.subheader("Estimate a bill")
    bills = state.bills()
    left, right = st.columns(2)
    units = left.number_input("Units (kWh)", 0.0, value=float(bills["units_kwh"].iloc[-1]) if len(bills) else 200.0)
    days = right.number_input("Days in the period", 1, 200, value=int(bills["days"].iloc[-1]) if len(bills) else 30)
    result = estimate_bill(units, saved, days)
    rows = [(f"Energy, {label}", f"{used:,.1f} × {price:,.2f}", amount) for label, used, price, amount in result.lines]
    rows += [("Fixed charge", "", result.fixed), ("Other charges", "", result.other), ("Duty or tax", f"{saved.percent:g}%", result.percent_amount)]
    st.metric("Estimated bill", state.money(result.total, 2))
    st.dataframe(
        pd.DataFrame([(a, b, state.money(v, 2)) for a, b, v in rows if v or a.startswith("Energy")], columns=["Charge", "Working", "Amount"]),
        hide_index=True, width="stretch",
    )
    if days > 45:
        st.write("Slab limits and monthly charges are scaled to the number of months in the period.")
    if len(bills) and pd.notna(bills["bill_amount"].iloc[-1]):
        actual = bills["bill_amount"].iloc[-1]
        latest = estimate_bill(bills["units_kwh"].iloc[-1], saved, int(bills["days"].iloc[-1])).total
        st.write(f"For your latest bill this tariff gives {state.money(latest, 2)}, and the bill says {state.money(actual, 2)}. A large gap means a charge is missing here.")
    st.caption("Your official bill may differ because of taxes, adjustments, subsidies and provider-specific rules.")
