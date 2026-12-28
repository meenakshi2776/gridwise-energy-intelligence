"""GridWise entry point. Run with: streamlit run app/main.py"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "src", ROOT / "app"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import streamlit as st
from components.layout import apply_styles, sidebar
from utils import state

st.set_page_config(page_title="GridWise", page_icon=str(ROOT / "app/static/icon.png"), layout="wide")
state.initialise()
apply_styles()

PAGES = {
    "Start": [
        st.Page("pages/home.py", title="Home", default=True),
        st.Page("pages/bill_analyzer.py", title="Bill Analyzer", url_path="bill-analyzer"),
        st.Page("pages/tariff.py", title="Tariff", url_path="tariff"),
    ],
    "Understand your use": [
        st.Page("pages/dashboard.py", title="Consumption Dashboard", url_path="dashboard"),
        st.Page("pages/comparison.py", title="Historical Comparison", url_path="comparison"),
        st.Page("pages/anomalies.py", title="Anomaly Detection", url_path="anomalies"),
    ],
    "Plan ahead": [
        st.Page("pages/prediction.py", title="Bill Prediction", url_path="prediction"),
        st.Page("pages/appliances.py", title="Appliance Estimator", url_path="appliances"),
        st.Page("pages/recommendations.py", title="Energy Recommendations", url_path="recommendations"),
    ],
    "GridWise": [st.Page("pages/about.py", title="About", url_path="about")],
}

st.logo(str(ROOT / "app/static/logo.png"), size="large")
page = st.navigation(PAGES)
sidebar()
page.run()
