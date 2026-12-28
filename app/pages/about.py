import json

import pandas as pd
import streamlit as st

from gridwise import config

results = json.loads((config.MODEL_DIR / "evaluation_results.json").read_text())

st.title("About GridWise")
st.write("GridWise helps households and small businesses make sense of their electricity bills. It was built by **Meenakshi Singanamala**.")
st.link_button("View the source code", "https://github.com/meenakshi2776/gridwise-energy-intelligence")

st.subheader("Privacy")
st.markdown(
    "- There is no account and no database. Your data is held in memory for this browser session only.\n"
    "- Uploaded bills are read in memory and never saved to disk. Only the figures you confirm are kept.\n"
    "- Connection numbers are masked when read, and are not kept with the bill or included in downloads.\n"
    "- **Clear my data** in the sidebar removes everything at once. Reloading the page does the same.\n"
    "- The app does not log file contents or figures, and usage tracking is off. The hosting provider may keep standard access logs, such as IP addresses."
)

st.subheader("How well the forecasts did")
st.write("Average percentage miss, on data the models had not seen. Lower is better.")
names = {"Naive": "Same as last bill", "Moving average": "Average of last three"}
clients, home = results["seasonal"]["test"], results["household_transfer"]["scores"]
st.dataframe(
    pd.DataFrame({
        "Method": [names["Naive"], names["Moving average"], "GridWise model (linear regression)"],
        f"{results['seasonal']['test_clients']} customers in Portugal, Jul to Dec 2014": [f"{clients[k]['mape']:.1f}%" for k in ("Naive", "Moving average", "Linear regression")],
        f"One household in France, {results['household_transfer']['months']} months": [f"{home[k]['mape']:.1f}%" for k in ("Naive", "Moving average", "Model")],
    }),
    hide_index=True, width="stretch",
)
st.write("Homes are harder to predict than larger customers, so the household figure is the one to expect. Neither dataset is from India, and accuracy there has not been measured.")

st.subheader("Limits")
st.markdown(
    "- Forecasts and cost estimates are not official bills.\n"
    "- A flagged period is a reason to look, not a diagnosis.\n"
    "- Reading a photo can misplace digits. Check every figure before saving.\n"
    "- The forecast knows nothing about weather or rate changes."
)

st.subheader("Data sources")
st.markdown(
    "- Hebrail, G. and Berard, A. (2006). [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54). UCI Machine Learning Repository. CC BY 4.0. Also the sample household, totalled by day.\n"
    "- Trindade, A. (2015). [ElectricityLoadDiagrams20112014](https://doi.org/10.24432/C58C86). UCI Machine Learning Repository. CC BY 4.0. Used in the hourly 321-client form prepared by Lai et al.\n"
    "- [Barlow](https://github.com/jpt/barlow) typeface by Jeremy Tribby, SIL Open Font License."
)
