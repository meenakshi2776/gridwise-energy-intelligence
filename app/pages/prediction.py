import pandas as pd
import streamlit as st
from components import charts
from components.layout import need_bills, sample_notice
from utils import state

from gridwise.forecasting.daily import forecast_week
from gridwise.forecasting.predict import NotEnoughHistory, forecast_next, load_artifacts

st.title("Bill Prediction")
sample_notice()
if not need_bills(3, "to estimate the next bill"):
    st.stop()

bills = state.bills()
try:
    result = forecast_next(bills)
except NotEnoughHistory as reason:
    st.warning(str(reason))
    st.stop()

days = (result.period_end - result.period_start).days + 1
cost = state.estimate_cost(result.units, days)
latest = bills.iloc[-1]

st.write(f"For **{result.period_start:%d %b} to {result.period_end:%d %b %Y}** ({days} days)")
a, b, c = st.columns(3)
a.metric("Expected use", f"{result.units:,.0f} kWh", f"{result.per_day / latest['kwh_per_day'] - 1:+.0%} a day on last bill", delta_color="off")
b.metric("Likely range", f"{result.low:,.0f} to {result.high:,.0f}", help="In testing, about 3 in 4 real bills fell inside this range.")
if cost:
    c.metric("Estimated bill", state.money(cost[0]))
    low, high = state.estimate_cost(result.low, days)[0], state.estimate_cost(result.high, days)[0]
    st.write(f"The bill would fall between {state.money(low)} and {state.money(high)} across that range, using {cost[1]}.")
else:
    c.metric("Estimated bill", "Needs a tariff")
    st.page_link("pages/tariff.py", label="Set your tariff to estimate the cost")
st.write("**This is an estimate, not an official bill.**")

charts.show(charts.forecast(bills, result), "forecast")

st.subheader("How this was worked out")
st.write(f"**Method:** {result.method}. {result.reason}")
st.write(f"**Range:** based on {result.range_basis}.")
model, details = load_artifacts()
if result.method == details["selected"]["seasonal"]:
    first, last = (pd.Timestamp(m) for m in details["training_months"])
    st.write(
        f"The model learned from {details['training_clients']} electricity customers in Portugal, {first:%b %Y} to {last:%b %Y}, "
        "most of them larger than a home. It works on relative changes, never on their size or season, and was checked on a French household it had not seen."
    )
with st.expander("What it cannot know"):
    st.markdown(
        "- Weather, holidays, guests, or appliances you are about to buy.\n"
        "- Rate changes, subsidies, arrears and one-off charges.\n"
        "- That last year's same month was unusual. If it was, this estimate leans the wrong way.\n"
        "- Anything about a bill you have not added. Gaps make the estimate weaker."
    )

daily = state.daily()
if daily is not None:
    st.subheader("The next seven days")
    try:
        with st.spinner("Testing methods on your last 28 days"):
            week = forecast_week(daily)
    except NotEnoughHistory as reason:
        st.info(str(reason))
    else:
        st.write(
            f"About **{week.forecast.sum():,.0f} kWh** over {len(week.forecast)} days. "
            f"{week.method} was chosen by testing each method on your last 28 days."
        )
        if len(week.forecast) < 7:
            st.write("Days that rely on a missing reading are left out.")
        left, right = st.columns(2, gap="large")
        left.dataframe(
            pd.DataFrame({"Day": [f"{d:%a %d %b %Y}" for d in week.forecast.index], "Expected kWh": week.forecast.round(1).to_numpy()}),
            hide_index=True, width="stretch",
        )
        right.dataframe(
            pd.DataFrame({"Method": week.scores.index, "Average miss (kWh a day)": week.scores["mae"].round(1).to_numpy()}),
            hide_index=True, width="stretch",
        )
