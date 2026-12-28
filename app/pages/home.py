import streamlit as st
from components.layout import meter
from utils import state

st.title("Understand your electricity usage")
st.write("GridWise reads your bills, shows where your use is heading, and estimates the next one. No smart meter and no sign-up needed.")

bills = state.bills()
if bills.empty:
    sample = state.sample_bills().iloc[-1]
    meter(sample["units_kwh"], f"A real house near Paris used this in {sample['period_start']:%B %Y}. Add your own bill to see yours here.")
else:
    latest = bills.iloc[-1]
    whose = "The sample household" if state.is_sample() else "You"
    meter(
        latest["units_kwh"],
        f"{whose} used this from {latest['period_start']:%d %b} to {latest['period_end']:%d %b %Y}, "
        f"about {latest['kwh_per_day']:.1f} kWh a day.",
    )

if bills.empty:
    st.subheader("Three ways to start")
    first, second, third = st.columns(3, gap="large")
    with first:
        st.write("**You have a bill.** Upload a PDF or photo, check what was read, and save it. You can also type it in.")
        if st.button("Add a bill", type="primary", width="stretch"):
            st.switch_page("pages/bill_analyzer.py")
    with second:
        st.write("**You have a spreadsheet.** Import past bills, daily units or meter readings from a CSV file.")
        if st.button("Import a CSV", width="stretch"):
            st.session_state["entry_method"] = "Import a CSV"
            st.switch_page("pages/bill_analyzer.py")
    with third:
        st.write("**You want to look around.** Load four years of real readings from one household.")
        if st.button("Explore a sample household", width="stretch"):
            state.load_sample()
            st.switch_page("pages/dashboard.py")
else:
    st.subheader("Where to go next")
    left, right = st.columns(2, gap="large")
    with left:
        st.page_link("pages/dashboard.py", label="See how your use has changed")
        st.page_link("pages/prediction.py", label="Estimate the next bill")
        st.page_link("pages/anomalies.py", label="Check for unusual periods")
    with right:
        st.page_link("pages/recommendations.py", label="Get suggestions based on your figures")
        st.page_link("pages/tariff.py", label="Set your tariff for cost estimates")
        st.page_link("pages/bill_analyzer.py", label="Add another bill")

st.subheader("How many bills you need")
st.table(
    {
        "Bills": ["1", "2", "3", "4", "13, one a month"],
        "What becomes available": [
            "Bill breakdown, daily average and appliance comparison",
            "Comparison with the previous bill",
            "Next bill estimate, assuming recent use continues",
            "Checks for unusual periods, which sharpen as you add more",
            "Next bill estimate that also uses last year, plus year-on-year comparison",
        ],
    }
)
