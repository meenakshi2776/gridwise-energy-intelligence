import pandas as pd
import streamlit as st
from components import charts
from components.layout import need_bills, sample_notice
from utils import state

from gridwise.bill_analysis import compare

st.title("Historical Comparison")
st.write("Changes in percent use the daily average, so a 28-day bill and a 33-day bill compare fairly.")
sample_notice()
if not need_bills(2, "to compare periods"):
    st.stop()

bills = state.bills()


def name(row) -> str:
    return f"{row['period_start']:%d %b %Y} to {row['period_end']:%d %b %Y}"


chosen = st.selectbox("Period to compare", bills.index[::-1], format_func=lambda i: name(bills.loc[i]))
current = bills.loc[chosen]
average = compare.average_per_day(bills.drop(index=chosen))
highest, lowest = compare.extremes(bills)

rows = []


def add(label: str, item) -> None:
    rows.append({
        "Compared with": label, "Period": name(item.other), "Days": int(item.other["days"]),
        "Units (kWh)": f"{item.other['units_kwh']:,.0f}", "Change in units": f"{item.unit_change:+,.0f}",
        "kWh a day": f"{item.other['kwh_per_day']:.1f}",
        "Change a day": f"{item.per_day_change:+.1f}" + (f" ({item.percent_change:+.0%})" if item.percent_change is not None else ""),
    })


previous, year = compare.previous_period(bills, chosen), compare.year_earlier(bills, chosen)
for item in (previous, year):
    if item:
        add(item.label, item)
for label, row in (("Highest period", highest), ("Lowest period", lowest)):
    if row["period_start"] != current["period_start"]:
        add(label, compare.Comparison(label, current, row))

a, b, c = st.columns(3)
a.metric("Units", f"{current['units_kwh']:,.0f} kWh", help=f"Over {int(current['days'])} days.")
b.metric("Average a day", f"{current['kwh_per_day']:.1f} kWh")
c.metric("Against your average", f"{current['kwh_per_day'] / average - 1:+.0%}" if average > 0 else "Not available",
         help=f"All your other periods average {average:.1f} kWh a day.")
st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
if any(item and item.lengths_differ for item in (previous, year)):
    st.caption("Some of these periods differ in length, so trust the change per day over the change in units.")
if not year:
    st.info("There is no bill from about a year before this one, so season cannot be ruled out as the cause of a change.")

if bills["period_start"].dt.year.nunique() >= 2:
    st.subheader("Year on year")
    charts.show(charts.years(bills), "years")
    st.caption("The latest year is in blue and earlier years are grey. Point at a line to see its year.")
    pivot = bills.assign(Year=bills["period_start"].dt.year, Month=bills["period_start"].dt.month)
    table = pivot.pivot_table(index="Month", columns="Year", values="kwh_per_day", aggfunc="mean").round(1)
    table.index = [pd.Timestamp(2000, m, 1).strftime("%B") for m in table.index]
    table.columns = table.columns.astype(str)
    with st.expander("See kWh a day as a table"):
        st.dataframe(table, width="stretch")
