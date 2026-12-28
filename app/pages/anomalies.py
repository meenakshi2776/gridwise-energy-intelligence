import streamlit as st
from components import charts
from components.layout import need_bills, sample_notice
from utils import state

from gridwise.anomaly_detection.billing import MIN_BILLS
from gridwise.anomaly_detection.daily import find_unusual_days

st.title("Anomaly Detection")
st.write("Each bill is compared with the ones before it. A flag means *worth checking*. It does not show a leak, a fault or an error.")
sample_notice()
if not need_bills(MIN_BILLS, "to have something to compare against"):
    st.stop()

bills, findings = state.bills(), state.findings()
if findings:
    st.subheader(f"{len(findings)} {'period' if len(findings) == 1 else 'periods'} worth checking")
else:
    st.subheader("Nothing unusual in your bills")
    st.write("Every period fits the pattern of the ones before it.")
charts.show(charts.period_bars(bills, "kwh_per_day", "kWh a day", "%{y:.1f} kWh a day", flagged={f.start for f in findings}), "bills")
if findings:
    st.caption("Amber bars are the flagged periods, listed below.")

for finding in reversed(findings):
    with st.expander(f"{finding.when}: unusually {finding.direction}", expanded=finding is findings[-1]):
        st.write(f"**What changed.** {finding.what_changed}")
        st.write(f"**How unusual.** {finding.how_unusual}")
        st.markdown("**Why it was flagged**\n" + "\n".join(f"- {reason}" for reason in finding.why_flagged))
        st.markdown("**What you could check**\n" + "\n".join(f"- {step}" for step in finding.investigate))

if len(bills) < 13:
    st.info("With under a year of bills, a normal seasonal rise can be flagged. This settles once there is a year to compare with.")

daily = state.daily()
if daily is not None:
    st.subheader("Unusual days")
    days = find_unusual_days(daily)
    if days.empty:
        st.write("No day stands out from the four weeks before it.")
    else:
        recent = daily.tail(365)
        shown = days[days.index >= recent.index[0]]
        st.write(f"{len(shown)} of the last {len(recent)} days differ sharply from the four weeks before them.")
        charts.show(charts.daily_line(recent, shown), "days")
        table = shown.sort_index(ascending=False)
        st.dataframe(
            {
                "Day": [f"{d:%a %d %b %Y}" for d in table.index],
                "kWh": table["units_kwh"].round(1).to_numpy(),
                "Typical": table["typical"].round(1).to_numpy(),
                "Change": [f"{c:+.0%}" for c in table["change"]],
                "Second check agrees": ["Yes" if f else "No" for f in table["forest_flag"]],
            },
            hide_index=True, width="stretch",
        )
        st.caption("The second check is an Isolation Forest, which looks at level and day-to-day change together. Days where both agree deserve attention first.")

with st.expander("How the checks work"):
    st.markdown(
        "- **Your own history.** Distance from the median of earlier bills, in typical deviations. Needs five earlier bills.\n"
        "- **Interquartile range.** Whether a bill falls well outside the middle half of earlier ones. Needs eight.\n"
        "- **Sudden change.** Daily use moving 40% or more from the last bill.\n"
        "- **Same time last year.** If use is within 20% of a year ago, the bill is treated as seasonal and not flagged.\n"
        "- **Daily readings.** Distance from the median of the previous 28 days."
    )
