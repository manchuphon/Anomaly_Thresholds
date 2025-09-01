# proto_dashboard_streamlit.py
import streamlit as st, pandas as pd
from pathlib import Path

st.set_page_config(page_title="Anomaly Prototype", layout="wide")

base = Path(__file__).resolve().parent
daily_path = base/"processed_data"/"data3"/"project_features_daily.csv"
alerts_path = base/"reports"/"alerts_realtime.csv"

st.title("Budget Anomaly Prototype (ERP-ready POC)")
st.caption("Use GLOBAL thresholds for every project.")

if not daily_path.exists():
    st.error(f"Daily features not found: {daily_path}")
    st.stop()

df = pd.read_csv(daily_path, parse_dates=["Date"])
st.sidebar.header("Filters")
projects = ["(All)"] + sorted(df["project_no."].astype(str).unique().tolist())
sel_proj = st.sidebar.selectbox("Project", projects)
s_codes = ["(All)"] + sorted(df["S-Code"].astype(str).unique().tolist())
sel_sc = st.sidebar.selectbox("S-Code", s_codes)

if alerts_path.exists():
    alerts = pd.read_csv(alerts_path, parse_dates=["Date"])
else:
    alerts = pd.DataFrame(columns=["project_no.","project_name","Date","S-Code","anomaly_type","reason","category"])

if sel_proj!="(All)":
    alerts = alerts[alerts["project_no."].astype(str)==sel_proj]
if sel_sc!="(All)":
    alerts = alerts[alerts["S-Code"].astype(str)==sel_sc]

st.subheader("Realtime Alerts")
st.dataframe(alerts.sort_values(["Date","project_no.","S-Code"]), use_container_width=True, height=500)

st.subheader("Recent Daily Snapshot")
snap = df.sort_values("Date").groupby(["project_no.","S-Code"]).tail(1)
if sel_proj!="(All)":
    snap = snap[snap["project_no."].astype(str)==sel_proj]
if sel_sc!="(All)":
    snap = snap[snap["S-Code"].astype(str)==sel_sc]
st.dataframe(snap[[
    "project_no.","project_name","S-Code","Date","Total Actual",
    "category_shift_score","dominance_margin","dominant_category",
    "cpp_dev_pct","cpp_zscore","PG Submit","burn_rate","burn_gap","tte_gap_pct"
]].sort_values(["project_no.","S-Code"]), use_container_width=True)

st.caption("Tip: run ETL → thresholds → anomaly_realtime first, then refresh this page.")
