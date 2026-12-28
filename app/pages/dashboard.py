import pandas as pd
import streamlit as st
from components import charts
from components.layout import meter, need_bills, sample_notice
from utils import state

from gridwise.bill_analysis import appliances as appliance_tools
from gridwise.bill_analysis import compare
from gridwise.forecasting.predict import NotEnoughHistory, forecast_next
from gridwise.recommendations.engine import recommend
from gridwise.reporting import exports

st.title("Consumption Dashboard")
sample_notice()
if not need_bills(1, "to see your dashboard"):
    st.stop()

bills = state.bills()
latest, previous, year = bills.iloc[-1], compare.previous_period(bills), compare.year_earlier(bills)
highest, lowest = compare.extremes(bills)


def amount(row) -> str:
    if pd.notna(row["bill_amount"]):
        return state.money(row["bill_amount"])
    if state.tariff():
        return f"~{state.money(state.estimate_cost(row['units_kwh'], int(row['days']))[0])}"
    return "Not given"


meter(latest["units_kwh"], f"Latest period, {latest['period_start']:%d %b} to {latest['period_end']:%d %b %Y} ({int(latest['days'])} days).")

a, b, c, d = st.columns(4)
a.metric("Average a day", f"{latest['kwh_per_day']:.1f} kWh",
         f"{previous.percent_change:+.0%} on last bill" if previous and previous.percent_change is not None else None,
         delta_color="off", help="Units divided by days, so bills of different lengths can be compared.")
b.metric("Latest bill", amount(latest), help="A ~ means it is estimated from your tariff because the bill had no amount.")
c.metric("Previous bill", amount(previous.other) if previous else "None yet")
d.metric("Total recorded", f"{bills['units_kwh'].sum():,.0f} kWh", help=f"Across {len(bills)} billing periods.")

if len(bills) >= 2:
    st.write(
        f"Your heaviest period was **{highest['period_start']:%b %Y}** at {highest['kwh_per_day']:.1f} kWh a day, "
        f"and your lightest was **{lowest['period_start']:%b %Y}** at {lowest['kwh_per_day']:.1f}."
        + (f" The latest is {year.percent_change:+.0%} against the same period last year." if year and year.percent_change is not None else "")
    )

    st.subheader("Units by billing period")
    charts.show(charts.period_bars(bills, "units_kwh", "kWh", "%{y:,.0f} kWh"), "units")

    st.subheader("Average daily use")
    charts.show(charts.trend(bills), "trend")

priced = bills.dropna(subset=["bill_amount"])
if len(priced) >= 2:
    st.subheader("Bill amounts")
    symbol = state.CURRENCIES[st.session_state["currency"]]
    charts.show(charts.period_bars(priced, "bill_amount", symbol, symbol + "%{y:,.0f}"), "amounts")
elif len(bills) >= 2 and state.tariff():
    st.subheader("Estimated bills")
    st.write("Worked out from your tariff, not taken from bills.")
    symbol = state.CURRENCIES[st.session_state["currency"]]
    costed = bills.assign(cost=[state.estimate_cost(u, int(n))[0] for u, n in zip(bills["units_kwh"], bills["days"])])
    charts.show(charts.period_bars(costed, "cost", symbol, "About " + symbol + "%{y:,.0f}"), "costs")

daily = state.daily()
if daily is not None:
    st.subheader("Daily use")
    span = st.segmented_control("Show", ["Last 90 days", "Last year", "Everything"], default="Last 90 days", required=True, key="daily_span")
    shown = daily.tail({"Last 90 days": 90, "Last year": 365}.get(span, len(daily)))
    charts.show(charts.daily_line(shown), "daily")

if daily is not None and daily.count() >= 30:
    st.subheader("How your days spread out")
    st.write(f"Half of your days fall between {daily.quantile(.25):.1f} and {daily.quantile(.75):.1f} kWh.")
    charts.show(charts.distribution(daily, "days"), "spread")
elif len(bills) >= 8:
    st.subheader("How your bills spread out")
    charts.show(charts.distribution(bills["kwh_per_day"], "bills"), "spread")

st.subheader("Take it with you")
left, right = st.columns(2)
left.download_button("Download data (CSV)", exports.bills_csv(bills), "gridwise_bills.csv", "text/csv", width="stretch")
if right.button("Prepare PDF report", width="stretch"):
    findings = state.findings()
    try:
        forecast = forecast_next(bills)
        cost = state.estimate_cost(forecast.units, (forecast.period_end - forecast.period_start).days + 1)
    except NotEnoughHistory:
        forecast = cost = None
    listed = st.session_state["appliances"]
    estimates = appliance_tools.estimate(listed) if len(listed) else None
    suggestions = recommend(bills, findings, daily, estimates, state.tariff(), state.pdf_money)
    st.session_state["report"] = exports.summary_pdf(
        bills, state.pdf_money, forecast, cost[0] if cost else None, findings, suggestions
    )
    st.session_state["report_for"] = len(bills)
if st.session_state.get("report") and st.session_state.get("report_for") == len(bills):
    right.download_button("Download PDF report", st.session_state["report"], "gridwise_report.pdf", "application/pdf", type="primary", width="stretch")

with st.expander("See the numbers as a table"):
    st.dataframe(bills[["period_start", "period_end", "days", "units_kwh", "kwh_per_day", "bill_amount"]], hide_index=True, width="stretch",
                 column_config={
                     "period_start": st.column_config.DateColumn("From", format="DD MMM YYYY"),
                     "period_end": st.column_config.DateColumn("To", format="DD MMM YYYY"),
                     "days": "Days",
                     "units_kwh": st.column_config.NumberColumn("Units (kWh)", format="%.0f"),
                     "kwh_per_day": st.column_config.NumberColumn("kWh a day", format="%.1f"),
                     "bill_amount": st.column_config.NumberColumn("Bill amount", format="%.2f"),
                 })
