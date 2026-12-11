"""FinSight — Financial Inclusion Analytics Warehouse Dashboard Entrypoint."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from dashboard.utils import inject_custom_css, render_sidebar_and_filters

st.set_page_config(
    page_title="FinSight | Financial Inclusion Analytics",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()

pages = [
    st.Page("pages/1_Executive_Overview.py", title="Executive Overview", icon=":material/dashboard:"),
    st.Page("pages/2_Portfolio_Risk.py", title="Portfolio Risk", icon=":material/shield:"),
    st.Page("pages/3_Collection_Performance.py", title="Collection Performance", icon=":material/payments:"),
    st.Page("pages/4_Repayment_Vintage.py", title="Repayment Vintage", icon=":material/timeline:"),
    st.Page("pages/5_Digital_Adoption_Intelligence.py", title="Digital Adoption Intelligence", icon=":material/insights:"),
]

pg = st.navigation(pages)
st.session_state["active_filters"] = render_sidebar_and_filters()
pg.run()
