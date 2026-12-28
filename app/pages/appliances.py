import pandas as pd
import streamlit as st
from components import charts
from utils import state

from gridwise.bill_analysis import appliances as tools
from gridwise.bill_analysis.tariff import estimate_bill

EXAMPLES = pd.DataFrame(
    [("Ceiling fan", 75, 3, 10, 30), ("LED light", 9, 6, 5, 30), ("Refrigerator", 150, 1, 8, 30), ("Television", 100, 1, 4, 30)],
    columns=tools.COLUMNS,
).astype({c: "float64" for c in tools.COLUMNS[1:]})

st.title("Appliance Estimator")
st.write(
    "List what you use and for how long. The wattage is on the label or in the manual. "
    "For anything that cycles on and off, such as a fridge, enter the hours it actually runs, often around 8 a day."
)


def load_examples() -> None:
    st.session_state["appliances"] = EXAMPLES.copy()
    st.session_state.pop("appliance_editor", None)


def clear_list() -> None:
    st.session_state["appliances"] = EXAMPLES.iloc[0:0].copy()
    st.session_state.pop("appliance_editor", None)


# The editor keeps its own edits, so it must start from a fixed table.
if "appliance_base" not in st.session_state or "appliance_editor" not in st.session_state:
    st.session_state["appliance_base"] = st.session_state["appliances"].copy()

edited = st.data_editor(
    st.session_state["appliance_base"], num_rows="dynamic", hide_index=True, width="stretch", key="appliance_editor",
    column_config={
        "Appliance": st.column_config.TextColumn(required=True, max_chars=40),
        "Watts": st.column_config.NumberColumn(min_value=1, max_value=20000, format="%.0f"),
        "Quantity": st.column_config.NumberColumn(min_value=1, max_value=200, step=1, format="%.0f", default=1),
        "Hours per day": st.column_config.NumberColumn(min_value=0, max_value=24, format="%.1f"),
        "Days per month": st.column_config.NumberColumn(min_value=0, max_value=31, step=1, format="%.0f", default=30),
    },
)
st.caption("Click a cell to change it. Add a row at the bottom. Select rows on the left to delete them.")
left, right = st.columns(2)
left.button("Fill with example appliances", on_click=load_examples, width="stretch", disabled=len(edited) > 0,
            help="Typical ratings to edit. They are not measurements.")
right.button("Clear the list", on_click=clear_list, width="stretch", disabled=len(edited) == 0)

if edited.empty:
    st.info("Add your first appliance in the table, or fill it with examples and edit them.")
    st.stop()
try:
    result = tools.estimate(edited)
except tools.ApplianceError as error:
    st.warning(str(error))
    st.stop()
st.session_state["appliances"] = edited.reset_index(drop=True)

total = result["kWh per month"].sum()
tariff = state.tariff()
cost = state.estimate_cost(total, 30)
a, b, c = st.columns(3)
a.metric("Estimated use a month", f"{total:,.0f} kWh")
b.metric("Estimated cost a month", state.money(cost[0]) if cost else "Needs a tariff", help=f"Using {cost[1]}." if cost else None)
bills = state.bills()
if len(bills) and not state.is_sample():
    metered = bills["kwh_per_day"].iloc[-1] * 30
    c.metric("Your meter, same length", f"{metered:,.0f} kWh", help="Latest bill scaled to 30 days.")
if not cost:
    st.page_link("pages/tariff.py", label="Set your tariff to estimate the cost")

if total > 0:
    charts.show(
        charts.horizontal(
            result["Appliance"].tolist(), result["kWh per month"].tolist(),
            [f"{k:,.0f} kWh, {s:.0%}" for k, s in zip(result["kWh per month"], result["Share"])], "kWh a month",
        ),
        "appliances",
    )
table = result.assign(Share=[f"{s:.0%}" for s in result["Share"]])
if cost and total:
    # Fixed charges do not belong to any one appliance, so only energy cost is split.
    energy = estimate_bill(total, tariff, 30).energy if tariff else cost[0]
    table["Energy cost"] = [state.money(energy * s) for s in result["Share"]]
st.dataframe(table, hide_index=True, width="stretch", column_config={
    "kWh per month": st.column_config.NumberColumn(format="%.1f"),
    **{column: st.column_config.NumberColumn(format="%g") for column in tools.COLUMNS[1:]},
})
st.caption("Watts × quantity × hours × days ÷ 1000. These are estimates from rated power, not meter readings. Real use depends on settings, age and how often a motor cycles.")
