import streamlit as st
from components.layout import need_bills, sample_notice
from utils import state

from gridwise.bill_analysis import appliances as tools
from gridwise.recommendations.engine import recommend

st.title("Energy Recommendations")
sample_notice()
listed = st.session_state["appliances"]
bills = state.bills()
if bills.empty and listed.empty:
    need_bills(1, "or list your appliances to get suggestions")
    st.stop()

if listed.empty:
    st.write("Based on your overall consumption. You have not listed any appliances, so nothing here claims to know which one uses the most.")
    st.page_link("pages/appliances.py", label="List your appliances for more specific suggestions")
else:
    st.write("Based on your bills and the appliance hours you entered. Appliance figures are estimates, not measurements.")

suggestions = recommend(
    bills, state.findings(), state.daily(), tools.estimate(listed) if len(listed) else None, state.tariff(), state.money
)
if not suggestions:
    st.subheader("Nothing stands out")
    if len(bills) < 4:
        st.write("There are not enough bills yet to see a pattern. Add a few more, or list your appliances.")
    else:
        st.write("Your use is steady against your own history. Keep adding bills and this page will change when your use does.")
for item in suggestions:
    with st.container(border=True):
        st.subheader(item.title)
        st.write(item.evidence)
        st.write(f"**What to do.** {item.action}")
        st.caption(f"From your {item.basis}")
