# etl_with_features.py
import os, sys, logging
import numpy as np
import pandas as pd
from pathlib import Path

BASE_DIR   = Path(__file__).resolve().parent
INPUT_DIR  = BASE_DIR / "data_best"
OUTPUT_DIR = BASE_DIR / "processed_data" / "data3"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE   = OUTPUT_DIR / "etl_with_features.log"

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8"),
              logging.StreamHandler(sys.stdout)])

EPS = 1e-9

REQUIRED = {
    "projects_master": ["project_no.","project_name","contract_value","start_date","end_date"],
    "cost_codes_master": ["g_code","s_code","description"],
    "actual_cost": [
        "project_no.","project_name","Date","G-Code","S-Code","Description",
        "BOQ","BG Overhead","BG Material","BG Labour","BG Subc.","Total Budget","BG Balance",
        "AC Overhead","AC Material","AC Labour","AC Subcontracter","Total Actual",
        "PG_Overhead","PG_Material","PG_Labour","PG_Subc","PG Submit","PG Certificate","PG Submit Bal.","To"
    ],
    "summary_cost": [
        "project_no.","project_name","Year","Month","Date","G-Code","S-Code","Description",
        "BOQ","Budget","Cost Saving","Purchase Cost","PR Pending","Budget Balance (PU)","Actual Cost (A/C)",
        "Unbook","Actual Cost (ALL)","Budget Balance (A/C)","Purchase Balance","Forecast","To be Order",
        "Variance Budget","Finance Cost","Finance Balance","To","PG_Overhead","PG_Material","PG_Labour","PG_Subc"
    ],
    "contract_data": ["project_no.","project_name","Description","Contract_Amount","Contract_Date"],
    "progress_payment": ["project_no.","project_name","Year","Month","Date","Period","Progress Submit","Certificate","Submit_Balance","Remark","Ref_No","No"]
}

def _load_csv(p, parse_dates=None):
    if not p.exists(): raise FileNotFoundError(str(p))
    df = pd.read_csv(p, encoding="utf-8-sig", parse_dates=parse_dates)
    if df.columns.duplicated().any():
        df = df.loc[:, ~df.columns.duplicated()]
    return df.reset_index(drop=True)

def _check_required(df, cols, name):
    miss = [c for c in cols if c not in df.columns]
    if miss: raise KeyError(f"[{name}] missing required columns: {miss}")

def _ensure_numeric(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

def _to_datetime(df, cols):
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_datetime(df[c], errors="coerce")

def _safe_div(a,b): return a / (b + EPS)

def load_all():
    proj = _load_csv(INPUT_DIR/"projects_master.csv", parse_dates=["start_date","end_date"])
    cost = _load_csv(INPUT_DIR/"cost_codes_master.csv")
    daily = _load_csv(INPUT_DIR/"actual_cost.csv", parse_dates=["Date"])
    monthly = _load_csv(INPUT_DIR/"summary_cost.csv", parse_dates=["Date"])
    contract = _load_csv(INPUT_DIR/"contract_data.csv", parse_dates=["Contract_Date"])
    if "project_no." not in contract.columns and "project_id" in contract.columns:
        contract = contract.rename(columns={"project_id":"project_no."})
    progress = _load_csv(INPUT_DIR/"progress_payment.csv", parse_dates=["Date"])

    _check_required(proj, REQUIRED["projects_master"], "projects_master")
    _check_required(cost, REQUIRED["cost_codes_master"], "cost_codes_master")
    _check_required(daily, REQUIRED["actual_cost"], "actual_cost")
    _check_required(monthly, REQUIRED["summary_cost"], "summary_cost")
    _check_required(contract, REQUIRED["contract_data"], "contract_data")
    _check_required(progress, REQUIRED["progress_payment"], "progress_payment")
    return proj, cost, daily, monthly, contract, progress

NUMERIC_DAILY = [
    "BOQ","BG Overhead","BG Material","BG Labour","BG Subc.","Total Budget","BG Balance",
    "AC Overhead","AC Material","AC Labour","AC Subcontracter","Total Actual",
    "PG_Overhead","PG_Material","PG_Labour","PG_Subc","PG Submit","PG Certificate","PG Submit Bal.","To"
]
NUMERIC_MONTHLY = [
    "BOQ","Budget","Cost Saving","Purchase Cost","PR Pending","Budget Balance (PU)","Actual Cost (A/C)",
    "Unbook","Actual Cost (ALL)","Budget Balance (A/C)","Purchase Balance","Forecast","To be Order",
    "Variance Budget","Finance Cost","Finance Balance","To","PG_Overhead","PG_Material","PG_Labour","PG_Subc"
]

def clean_daily(d):
    _ensure_numeric(d, NUMERIC_DAILY); _to_datetime(d, ["Date"])
    before = len(d)
    d = d.drop_duplicates(subset=["project_no.","S-Code","Date"]).reset_index(drop=True)
    if len(d)<before: logging.info(f"[daily] dropped {before-len(d)} duplicate rows")
    return d.fillna(0)

def clean_monthly(m):
    _ensure_numeric(m, NUMERIC_MONTHLY); _to_datetime(m, ["Date"])
    before=len(m)
    m = m.drop_duplicates(subset=["project_no.","S-Code","Year","Month"]).reset_index(drop=True)
    if len(m)<before: logging.info(f"[monthly] dropped {before-len(m)} duplicate rows")
    return m.fillna(0)

def add_evm_daily(df, proj):
    proj_use = proj[["project_no.","contract_value","start_date","end_date"]]
    df = df.merge(proj_use, on="project_no.", how="left")
    df = df.sort_values(["project_no.","S-Code","Date"]).reset_index(drop=True)
    df["BAC_sc"] = df.groupby(["project_no.","S-Code"])["Total Budget"].transform("sum")
    df["ACWP_cum"] = df.groupby(["project_no.","S-Code"])["Total Actual"].cumsum()
    df["BCWP_cum"] = df.groupby(["project_no.","S-Code"])["PG Certificate"].cumsum()
    df["BCWS_cum"] = df.groupby(["project_no.","S-Code"])["Total Budget"].cumsum()
    df["CPI"] = _safe_div(df["BCWP_cum"], df["ACWP_cum"])
    df["SPI"] = _safe_div(df["BCWP_cum"], df["BCWS_cum"])
    df["EAC"] = df["ACWP_cum"] + _safe_div((df["BAC_sc"]-df["BCWP_cum"]), df["CPI"].replace(0,np.nan).fillna(1.0))
    df["days_since_start"] = (df["Date"]-df["start_date"]).dt.days.clip(lower=0)
    df["total_project_days"] = (df["end_date"]-df["start_date"]).dt.days.replace(0,1)
    df["project_progress_pct"] = (df["days_since_start"]/df["total_project_days"]).clip(0,1)
    return df

def _group_rolling_mean(df, group_cols, target_col, window, minp=1):
    return (df.sort_values(group_cols+["Date"])
              .groupby(group_cols, group_keys=False)[target_col]
              .rolling(window, min_periods=minp).mean()
              .reset_index(level=group_cols, drop=True))

def add_features_daily(df):
    grp = ["project_no.","S-Code"]
    df = df.sort_values(grp+["Date"]).reset_index(drop=True)

    # category mix
    df["material_pct"] = _safe_div(df["AC Material"], df["Total Actual"]).clip(0,1)
    df["labour_pct"]   = _safe_div(df["AC Labour"], df["Total Actual"]).clip(0,1)
    df["overhead_pct"] = _safe_div(df["AC Overhead"], df["Total Actual"]).clip(0,1)
    df["subc_pct"]     = _safe_div(df["AC Subcontracter"], df["Total Actual"]).clip(0,1)

    for col in ["material_pct","labour_pct","overhead_pct","subc_pct","Total Actual"]:
        df[f"{col}_7d_mean"] = _group_rolling_mean(df, grp, col, 7, 1)
    df["material_shift"] = (df["material_pct"]-df["material_pct_7d_mean"]).abs()
    df["labour_shift"]   = (df["labour_pct"]  -df["labour_pct_7d_mean"]).abs()
    df["overhead_shift"] = (df["overhead_pct"]-df["overhead_pct_7d_mean"]).abs()
    df["subc_shift"]     = (df["subc_pct"]    -df["subc_pct_7d_mean"]).abs()
    df["category_shift_score"] = df[["material_shift","labour_shift","overhead_shift","subc_shift"]].sum(axis=1)

    # dominance
    mix = pd.concat([
        df["material_pct"].rename("Material"),
        df["labour_pct"].rename("Labour"),
        df["overhead_pct"].rename("Overhead"),
        df["subc_pct"].rename("Subc"),
    ], axis=1)
    df["dominant_category"] = mix.idxmax(axis=1)
    df["dominant_share"]    = mix.max(axis=1)
    df["second_share"]      = mix.apply(lambda r: r.nlargest(2).iloc[-1] if (r.notna().sum()>=2) else 0, axis=1)
    df["dominance_margin"]  = (df["dominant_share"]-df["second_share"]).clip(lower=0)

    # CPP
    df["cost_per_progress"] = _safe_div(df["Total Actual"], df["PG Submit"])
    df["cpp_7d_mean"] = _group_rolling_mean(df, grp, "cost_per_progress", 7, 1)
    df["cpp_7d_std"] = (df.groupby(grp, group_keys=False)["cost_per_progress"]
                          .rolling(7, min_periods=2).std()
                          .reset_index(level=grp, drop=True).fillna(0))
    df["cpp_residual"] = (df["cost_per_progress"] - df["cpp_7d_mean"]).replace([np.inf,-np.inf],0).fillna(0)
    df["cpp_dev_pct"]  = _safe_div(df["cpp_residual"], df["cpp_7d_mean"]).replace([np.inf,-np.inf],0).fillna(0)
    df["cpp_zscore"]   = np.where(df["cpp_7d_std"]>0, df["cpp_residual"]/df["cpp_7d_std"], 0.0)

    # Burn features
    df["cumulative_actual"] = df.groupby(grp)["Total Actual"].cumsum()
    df["burn_rate"]         = _safe_div(df["cumulative_actual"], df["BAC_sc"])
    df["burn_rate_delta"]   = df.groupby(grp)["burn_rate"].diff().fillna(0)
    df["burn_gap"]          = (df["burn_rate"] - df["project_progress_pct"]).clip(-1,1)

    df["remaining_budget"]     = (df["BAC_sc"] - df["ACWP_cum"]).clip(lower=0)
    df["daily_actual_7d_mean"] = _group_rolling_mean(df, grp, "Total Actual", 7, 1).fillna(0)
    df["remaining_days"]       = (df["total_project_days"] - df["days_since_start"]).clip(lower=0)
    df["tte_days"]             = _safe_div(df["remaining_budget"], df["daily_actual_7d_mean"])
    df["tte_gap_pct"]          = np.where(df["remaining_days"]>0, (df["tte_days"]-df["remaining_days"])/ (df["remaining_days"]+EPS), 0.0)

    num = df.select_dtypes(include=[np.number]).columns
    df[num] = df[num].replace([np.inf,-np.inf], np.nan).fillna(0)
    return df

def add_evm_monthly(dfm, proj):
    # simple monthly EVM
    proj_use = proj[["project_no.","contract_value","start_date","end_date"]]
    dfm = dfm.merge(proj_use, on="project_no.", how="left")
    dfm = dfm.sort_values(["project_no.","S-Code","Year","Month"]).reset_index(drop=True)
    dfm["BAC_sc"] = dfm.groupby(["project_no.","S-Code"])["Budget"].transform("sum")
    dfm["ACWP_cum"] = dfm.groupby(["project_no.","S-Code"])["Actual Cost (A/C)"].cumsum()
    dfm["BCWS_cum"] = dfm.groupby(["project_no.","S-Code"])["Budget"].cumsum()
    dfm["BCWP_month"] = dfm["PG_Overhead"]+dfm["PG_Material"]+dfm["PG_Labour"]+dfm["PG_Subc"]
    dfm["BCWP_cum"] = dfm.groupby(["project_no.","S-Code"])["BCWP_month"].cumsum()
    dfm["CPI"] = _safe_div(dfm["BCWP_cum"], dfm["ACWP_cum"])
    dfm["SPI"] = _safe_div(dfm["BCWP_cum"], dfm["BCWS_cum"])
    dfm["EAC"] = dfm["ACWP_cum"] + _safe_div((dfm["BAC_sc"]-dfm["BCWP_cum"]), dfm["CPI"].replace(0,np.nan).fillna(1.0))
    return dfm

def finalize(df):
    if df.columns.duplicated().any():
        df = df.loc[:, ~df.columns.duplicated()]
    num = df.select_dtypes(include=[np.number]).columns
    df[num] = df[num].replace([np.inf,-np.inf], np.nan).fillna(0)
    return df.reset_index(drop=True)

def main():
    logging.info("Loading CSVs ...")
    proj,cost,daily,monthly,contract,progress = load_all()
    logging.info("Cleaning ...")
    daily = clean_daily(daily); monthly = clean_monthly(monthly)
    # attach contract amount if available
    if "Contract_Amount" in contract.columns:
        c_use = contract[["project_no.","Contract_Amount"]].drop_duplicates("project_no.")
        daily = daily.merge(c_use, on="project_no.", how="left")
        monthly = monthly.merge(c_use, on="project_no.", how="left")
    logging.info("Adding EVM ...")
    daily   = add_evm_daily(daily, proj)
    monthly = add_evm_monthly(monthly, proj)
    logging.info("Adding features ...")
    daily   = add_features_daily(daily)
    # monthly features (optional) – keep monthly as is
    daily = finalize(daily); monthly = finalize(monthly)
    daily.to_csv(OUTPUT_DIR/"project_features_daily.csv", index=False, encoding="utf-8-sig")
    monthly.to_csv(OUTPUT_DIR/"project_features_monthly.csv", index=False, encoding="utf-8-sig")
    logging.info(f"Saved daily -> {OUTPUT_DIR/'project_features_daily.csv'}")
    logging.info(f"Saved monthly -> {OUTPUT_DIR/'project_features_monthly.csv'}")
    print("✅ ETL done.")
if __name__=="__main__":
    main()
