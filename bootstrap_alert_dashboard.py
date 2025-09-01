# bootstrap_alert_dashboard.py
# -*- coding: utf-8 -*-
"""
Create a full working anomaly detection project in one shot.

Usage:
    python3 bootstrap_alert_dashboard.py --base-dir /path/to/Anomaly_system
"""

import os
import argparse
from pathlib import Path
from textwrap import dedent

def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-dir", required=True, help="Where to create the project folder")
    args = ap.parse_args()

    base = Path(args.base_dir).expanduser().resolve()
    print(f"📁 Creating project at: {base}")

    # --- Directories ---
    (base / "data_best").mkdir(parents=True, exist_ok=True)
    (base / "processed_data" / "data3").mkdir(parents=True, exist_ok=True)
    (base / "reports" / "plots").mkdir(parents=True, exist_ok=True)

    # ======================== utils_thresholds.py ========================
    utils_thresholds_py = dedent(r'''
    # utils_thresholds.py
    import pandas as pd

    REQUIRED_KEYS = [
        "category_shift_score_th","dominance_margin_min","min_total_actual_for_dom",
        "cpp_zscore_min","cpp_dev_pct_thr","pg_submit_min",
        "burn_rate_th","burn_gap_quantile","tte_gap_pct_th","burn_rate_delta_th","version"
    ]

    def load_global_thresholds(path: str) -> dict:
        df = pd.read_csv(path)
        if 'project_no.' in df.columns:
            mask = df['project_no.'].astype(str).str.upper()=='GLOBAL'
            row = df[mask].iloc[0] if mask.any() else df.iloc[0]
        else:
            row = df.iloc[0]
        def getf(k, default):
            try:
                return float(row.get(k, default))
            except Exception:
                return float(default)
        th = {
            "category_shift_score_th": getf("category_shift_score_th", 0.22),
            "dominance_margin_min"   : getf("dominance_margin_min",   0.16),
            "min_total_actual_for_dom": getf("min_total_actual_for_dom", 100000),
            "cpp_zscore_min"         : getf("cpp_zscore_min", 1.5),
            "cpp_dev_pct_thr"        : getf("cpp_dev_pct_thr", 0.30),
            "pg_submit_min"          : getf("pg_submit_min", 60000),
            "burn_rate_th"           : getf("burn_rate_th", 0.86),
            "burn_gap_quantile"      : getf("burn_gap_quantile", 0.96),
            "tte_gap_pct_th"         : getf("tte_gap_pct_th", -0.30),
            "burn_rate_delta_th"     : getf("burn_rate_delta_th", 0.07),
            "version"                : str(row.get("version","GLOBAL-STD")),
        }
        return th
    ''').lstrip()
    write_file(base/"utils_thresholds.py", utils_thresholds_py)

    # ======================== thresholds.csv (GLOBAL-STD) ========================
    thresholds_csv = dedent(r'''
    project_no.,category_shift_score_th,dominance_margin_min,min_total_actual_for_dom,cpp_zscore_min,cpp_dev_pct_thr,pg_submit_min,burn_rate_th,burn_gap_quantile,tte_gap_pct_th,burn_rate_delta_th,version
    GLOBAL,0.22,0.16,100000,1.50,0.30,60000,0.86,0.96,-0.30,0.07,GLOBAL-STD
    ''').lstrip()
    write_file(base/"thresholds.csv", thresholds_csv)

    # ======================== README.md ========================
    readme_md = dedent(r'''
    # Realtime Budget Anomaly System (Prototype)

    ## 1) โครงสร้างโปรเจกต์
    ```
    data_best/                       # วาง CSV ต้นทางที่นี่
      ├─ projects_master.csv
      ├─ cost_codes_master.csv
      ├─ actual_cost.csv
      ├─ summary_cost.csv
      ├─ contract_data.csv
      └─ progress_payment.csv
    processed_data/
      └─ data3/
          ├─ project_features_daily.csv
          └─ project_features_monthly.csv
    reports/
      ├─ anomaly_state.csv           # สถานะ cooldown (สร้างภายหลัง)
      └─ plots/
    etl_with_features.py
    build_thresholds_auto.py
    anomaly_realtime.py
    plot_and_corr.py
    seed_anomaly_state.py
    proto_dashboard_streamlit.py
    utils_thresholds.py
    thresholds.csv
    requirements.txt
    README.md
    ```

    ## 2) ติดตั้ง
    ```bash
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    ```

    ## 3) ขั้นตอนรัน
    1) ETL:
    ```bash
    python etl_with_features.py
    ```

    2) (ทางเลือก) สร้าง threshold อัตโนมัติ:
    ```bash
    python build_thresholds_auto.py \
      --daily processed_data/data3/project_features_daily.csv \
      --out thresholds.csv
    ```

    3) รันแจ้งเตือนแบบ realtime:
    ```bash
    python anomaly_realtime.py \
      --daily processed_data/data3/project_features_daily.csv \
      --thresholds thresholds.csv \
      --outdir reports \
      --cooldown 5
    ```

    4) กราฟและคอร์เรเลชัน:
    ```bash
    python plot_and_corr.py \
      --daily processed_data/data3/project_features_daily.csv \
      --thresholds thresholds.csv \
      --outdir reports
    ```

    5) (POC) Dashboard:
    ```bash
    streamlit run proto_dashboard_streamlit.py
    ```

    ## 4) คำอธิบายสั้น
    - ETL รวม features สำหรับ 3 logic:
      - Category Dominance Shift (สัดส่วนค่าใช้จ่ายเบี้ยว)
      - High CPP (ต้นทุนต่อความก้าวหน้าสูงผิดปกติ)
      - Burn Rate Risk (ใช้งบสะสมเกิน timeline/EVM)
    - Thresholds แบบ GLOBAL ใช้ทุกโปรเจกต์เหมือนกัน
    - Cooldown เพื่อกัน alert ซ้ำ

    ## 5) หมายเหตุ
    - ชื่อคอลัมน์ต้องตรงสเปคที่กำหนดไว้ในไฟล์ ETL
    ''').lstrip()
    write_file(base/"README.md", readme_md)

    # ======================== requirements.txt ========================
    requirements_txt = dedent(r'''
    pandas==2.2.2
    numpy==1.26.4
    matplotlib==3.8.4
    seaborn==0.13.2
    scikit-learn==1.4.2
    streamlit==1.36.0
    ''').lstrip()
    write_file(base/"requirements.txt", requirements_txt)

    # ======================== etl_with_features.py ========================
    etl_with_features_py = dedent(r'''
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
    ''').lstrip()
    write_file(base/"etl_with_features.py", etl_with_features_py)

    # ======================== build_thresholds_auto.py ========================
    build_thresholds_auto_py = dedent(r'''
    # build_thresholds_auto.py
    import argparse, pandas as pd, numpy as np, logging, sys
    from pathlib import Path

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", handlers=[logging.StreamHandler(sys.stdout)])

    def main():
        ap = argparse.ArgumentParser()
        ap.add_argument("--daily", required=True)
        ap.add_argument("--out", required=True)
        ap.add_argument("--cat_q", type=float, default=0.95)
        ap.add_argument("--cpp_z_q", type=float, default=0.90)
        ap.add_argument("--cpp_dev_q", type=float, default=0.90)
        ap.add_argument("--burn_rate_q", type=float, default=0.90)
        ap.add_argument("--burn_gap_q", type=float, default=0.96)
        ap.add_argument("--dom_margin_min", type=float, default=0.16)
        ap.add_argument("--min_actual_dom", type=float, default=100000)
        ap.add_argument("--pg_min", type=float, default=60000)
        ap.add_argument("--tte_gap_th", type=float, default=-0.30)
        ap.add_argument("--br_delta_th", type=float, default=0.07)
        args = ap.parse_args()

        df = pd.read_csv(args.daily, parse_dates=["Date"])
        for c in ["category_shift_score","dominance_margin","Total Actual","cpp_zscore","cpp_dev_pct","PG Submit","burn_rate","burn_gap","burn_rate_delta","tte_gap_pct"]:
            if c not in df.columns: raise KeyError(f"missing feature: {c}")

        def qsafe(s, q, default):
            s = pd.to_numeric(s, errors="coerce").dropna()
            if len(s)<5: return default
            return float(s.quantile(q))

        row = {
            "project_no.": "GLOBAL",
            "category_shift_score_th": qsafe(df["category_shift_score"], args.cat_q, 0.22),
            "dominance_margin_min": args.dom_margin_min,
            "min_total_actual_for_dom": args.min_actual_dom,
            "cpp_zscore_min": qsafe(df["cpp_zscore"], args.cpp_z_q, 1.5),
            "cpp_dev_pct_thr": qsafe(df["cpp_dev_pct"], args.cpp_dev_q, 0.30),
            "pg_submit_min": args.pg_min,
            "burn_rate_th": qsafe(df["burn_rate"], args.burn_rate_q, 0.86),
            "burn_gap_quantile": args.burn_gap_q,
            "tte_gap_pct_th": args.tte_gap_th,
            "burn_rate_delta_th": args.br_delta_th,
            "version": "GLOBAL-AUTO-QUICK"
        }
        out = Path(args.out)
        out.write_text(pd.DataFrame([row]).to_csv(index=False), encoding="utf-8")
        logging.info("Wrote thresholds -> %s", out)
        print("✅ thresholds.csv updated.")
    if __name__=="__main__":
        main()
    ''').lstrip()
    write_file(base/"build_thresholds_auto.py", build_thresholds_auto_py)

    # ======================== anomaly_realtime.py ========================
    anomaly_realtime_py = dedent(r'''
    # anomaly_realtime.py
    import argparse, pandas as pd, numpy as np, logging, sys
    from pathlib import Path
    from datetime import timedelta
    from utils_thresholds import load_global_thresholds

    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s", handlers=[logging.StreamHandler(sys.stdout)])

    REQ = [
        "project_no.","project_name","Date","S-Code",
        "Total Actual","category_shift_score","dominance_margin","dominant_category",
        "cost_per_progress","cpp_7d_mean","cpp_7d_std","cpp_residual","cpp_dev_pct","cpp_zscore","PG Submit",
        "burn_rate","burn_gap","burn_rate_delta","tte_gap_pct"
    ]

    def apply_rules(df, th):
        # Category Shift
        cat = (df["category_shift_score"]>=th["category_shift_score_th"]) & \
              (df["dominance_margin"]>=th["dominance_margin_min"]) & \
              (df["Total Actual"]>=th["min_total_actual_for_dom"])
        df_cs = df.loc[cat, ["project_no.","project_name","Date","S-Code","dominant_category"]].copy()
        df_cs["anomaly_type"]="CategoryShift"
        df_cs["reason"]= "Category shift vs 7d baseline"
        df_cs["category"]= df_cs["dominant_category"]

        # High CPP
        cpp = (df["PG Submit"]>=th["pg_submit_min"]) & ( (df["cpp_zscore"]>=th["cpp_zscore_min"]) | (df["cpp_dev_pct"]>=th["cpp_dev_pct_thr"]) )
        df_cpp = df.loc[cpp, ["project_no.","project_name","Date","S-Code"]].copy()
        df_cpp["anomaly_type"]="HighCPP"
        df_cpp["reason"]="CPP > rolling baseline"
        df_cpp["category"]=""

        # Burn Rate Risk
        # group quantile for burn_gap
        def grp_quantile(g):
            g = pd.to_numeric(g, errors="coerce").dropna()
            if len(g)<10: return np.nan
            return g.quantile(th["burn_gap_quantile"])
        qgap = df.groupby(["project_no.","S-Code"])["burn_gap"].transform(grp_quantile).fillna(df["burn_gap"].quantile(th["burn_gap_quantile"]))
        br = (df["burn_rate"]>=th["burn_rate_th"]) | (df["burn_gap"]>=qgap) | (df["tte_gap_pct"]<=th["tte_gap_pct_th"]) | (df["burn_rate_delta"]>=th["burn_rate_delta_th"])
        df_br = df.loc[br, ["project_no.","project_name","Date","S-Code"]].copy()
        df_br["anomaly_type"]="BurnRateRisk"
        df_br["reason"]="BurnRate/GAP/TTE/Delta"
        df_br["category"]=""

        alerts = pd.concat([df_cs, df_cpp, df_br], ignore_index=True).drop_duplicates(subset=["project_no.","S-Code","Date","anomaly_type"])
        return alerts

    def load_state(path: Path):
        if path.exists():
            st = pd.read_csv(path, parse_dates=["last_alert_date"])
            for c in ["project_no.","S-Code","anomaly_type","last_alert_date"]:
                if c not in st.columns:
                    raise KeyError(f"state missing column: {c}")
            return st
        return pd.DataFrame(columns=["project_no.","S-Code","anomaly_type","last_alert_date"])

    def save_state(path: Path, state: pd.DataFrame):
        path.parent.mkdir(parents=True, exist_ok=True)
        state.to_csv(path, index=False, encoding="utf-8-sig")

    def apply_cooldown(alerts: pd.DataFrame, state: pd.DataFrame, cooldown_days: int):
        if cooldown_days<=0:
            # update state with latest dates anyway
            st_new = alerts.groupby(["project_no.","S-Code","anomaly_type"])["Date"].max().reset_index()
            st_new = st_new.rename(columns={"Date":"last_alert_date"})
            st_new["last_alert_date"] = pd.to_datetime(st_new["last_alert_date"])
            merged = state.merge(st_new, on=["project_no.","S-Code","anomaly_type"], how="outer")
            merged["last_alert_date"] = pd.to_datetime(merged["last_alert_date_y"]).fillna(pd.to_datetime(merged["last_alert_date_x"]))
            merged = merged[["project_no.","S-Code","anomaly_type","last_alert_date"]].copy()
            return alerts.copy(), merged.reset_index(drop=True)

        state = state.copy()
        state["last_alert_date"] = pd.to_datetime(state["last_alert_date"], errors="coerce")

        # merge last dates into alerts
        alerts = alerts.copy()
        alerts["Date"] = pd.to_datetime(alerts["Date"])
        merged = alerts.merge(state, on=["project_no.","S-Code","anomaly_type"], how="left")
        mask_keep = merged["last_alert_date"].isna() | ((merged["Date"] - merged["last_alert_date"]).dt.days >= cooldown_days)
        active_alerts = merged.loc[mask_keep, ["project_no.","project_name","Date","S-Code","anomaly_type","reason","category"]].copy()

        # update state to latest alert date per key
        st_new = pd.concat([
            state,
            active_alerts.groupby(["project_no.","S-Code","anomaly_type"])["Date"].max().reset_index().rename(columns={"Date":"last_alert_date"})
        ], ignore_index=True)
        st_new["last_alert_date"] = pd.to_datetime(st_new["last_alert_date"])
        st_new = st_new.sort_values("last_alert_date").drop_duplicates(subset=["project_no.","S-Code","anomaly_type"], keep="last")
        return active_alerts.reset_index(drop=True), st_new.reset_index(drop=True)

    def main():
        ap = argparse.ArgumentParser()
        ap.add_argument("--daily", required=True)
        ap.add_argument("--thresholds", required=True)
        ap.add_argument("--outdir", required=True)
        ap.add_argument("--cooldown", type=int, default=5)
        ap.add_argument("--date_from", default=None)
        ap.add_argument("--date_to", default=None)
        args = ap.parse_args()

        outdir = Path(args.outdir); outdir.mkdir(parents=True, exist_ok=True)
        state_path = outdir / "anomaly_state.csv"

        logging.info("==== Realtime Anomaly Detection (GLOBAL thresholds) ====")
        th = load_global_thresholds(args.thresholds)
        logging.info("Thresholds | cat_shift>=%.3f & dom_margin>=%.2f (min_actual=%d) | cpp_z>=%.2f OR cpp_dev>=%.2f (PG>=%d) | burn_rate>=%.2f OR burn_gap@q=%.3f OR tte<=%.2f OR br_delta>=%.2f | version=%s",
                     th['category_shift_score_th'], th['dominance_margin_min'], th['min_total_actual_for_dom'],
                     th['cpp_zscore_min'], th['cpp_dev_pct_thr'], th['pg_submit_min'],
                     th['burn_rate_th'], th['burn_gap_quantile'], th['tte_gap_pct_th'], th['burn_rate_delta_th'], th['version'])

        df = pd.read_csv(args.daily, parse_dates=["Date"])
        for c in REQ:
            if c not in df.columns: raise KeyError(f"[daily-features] missing required column: {c}")
        if args.date_from:
            df = df[df["Date"]>=pd.to_datetime(args.date_from)]
        if args.date_to:
            df = df[df["Date"]<=pd.to_datetime(args.date_to)]

        alerts = apply_rules(df, th)
        state_prev = load_state(state_path)
        alerts_active, state_new = apply_cooldown(alerts, state_prev, args.cooldown)

        # exports
        if len(alerts_active)==0:
            logging.info("No active alerts after cooldown.")
            save_state(state_path, state_new)
            return

        alerts_active = alerts_active.sort_values(["project_no.","S-Code","Date","anomaly_type"])
        alerts_path = outdir/"alerts_realtime.csv"
        alerts_active.to_csv(alerts_path, index=False, encoding="utf-8-sig")

        # metrics
        m = alerts_active.groupby("anomaly_type").size().reset_index(name="count")
        m["percentage"] = (m["count"] / m["count"].sum() * 100).round(2)
        logging.info("\n--- METRICS ---\n%s", m.to_string(index=False))
        byp = alerts_active.groupby(["project_no.","anomaly_type"]).size().reset_index(name="count")
        logging.info("\n--- BY PROJECT ---\n%s", byp.to_string(index=False))

        save_state(state_path, state_new)
        print(f"✅ Alerts -> {alerts_path}")
        print(f"✅ State  -> {state_path}")

    if __name__=="__main__":
        main()
    ''').lstrip()
    write_file(base/"anomaly_realtime.py", anomaly_realtime_py)

    # ======================== plot_and_corr.py ========================
    plot_and_corr_py = dedent(r'''
    # plot_and_corr.py
    import argparse, pandas as pd, numpy as np, matplotlib.pyplot as plt, seaborn as sns
    from pathlib import Path
    from utils_thresholds import load_global_thresholds

    def main():
        ap = argparse.ArgumentParser()
        ap.add_argument("--daily", required=True)
        ap.add_argument("--thresholds", required=True)
        ap.add_argument("--outdir", required=True)
        args = ap.parse_args()

        outdir = Path(args.outdir); (outdir/"plots").mkdir(parents=True, exist_ok=True)
        th = load_global_thresholds(args.thresholds)
        df = pd.read_csv(args.daily, parse_dates=["Date"])

        # Histograms with threshold lines
        plots = [
            ("category_shift_score","Category Shift Score","cat_shift_score_hist.png", th["category_shift_score_th"]),
            ("cpp_dev_pct","CPP Deviation (%)","cpp_dev_hist.png", th["cpp_dev_pct_thr"]),
            ("burn_rate","Burn Rate","burn_rate_hist.png", th["burn_rate_th"]),
            ("burn_gap","Burn Gap (burn_rate - timeline)","burn_gap_hist.png", np.nan)
        ]
        for col, title, fname, vline in plots:
            if col not in df.columns: continue
            plt.figure()
            sns.histplot(df[col].dropna(), bins=50)
            if pd.notna(vline): plt.axvline(vline, color="red", linestyle="--", label=f"threshold={vline:.3f}"); plt.legend()
            plt.title(title); plt.tight_layout()
            plt.savefig(outdir/"plots"/fname, dpi=150); plt.close()

        # Correlation heatmap (selected features)
        feat = ["category_shift_score","material_shift","labour_shift","overhead_shift","subc_shift",
                "cpp_dev_pct","cpp_zscore","burn_rate","burn_rate_delta","burn_gap","tte_gap_pct","Total Actual","PG Submit"]
        use = [c for c in feat if c in df.columns]
        corr = df[use].corr(numeric_only=True)
        plt.figure(figsize=(10,8))
        sns.heatmap(corr, annot=False, cmap="coolwarm", center=0)
        plt.title("Feature Correlation")
        plt.tight_layout()
        plt.savefig(outdir/"plots"/"corr_heatmap.png", dpi=150); plt.close()
        print(f"✅ Plots saved -> {outdir/'plots'}")

    if __name__=="__main__":
        main()
    ''').lstrip()
    write_file(base/"plot_and_corr.py", plot_and_corr_py)

    # ======================== seed_anomaly_state.py ========================
    seed_anomaly_state_py = dedent(r'''
    # seed_anomaly_state.py
    import argparse, pandas as pd
    from pathlib import Path

    def main():
        ap = argparse.ArgumentParser()
        ap.add_argument("--daily", required=True)
        ap.add_argument("--outdir", required=True)
        ap.add_argument("--project", default=None)
        ap.add_argument("--date", required=True, help="YYYY-MM-DD to seed state")
        args = ap.parse_args()

        df = pd.read_csv(args.daily, parse_dates=["Date"])
        if args.project:
            df = df[df["project_no."].astype(str)==str(args.project)]
        keys = df[["project_no.","S-Code"]].drop_duplicates()
        st = []
        for _,r in keys.iterrows():
            for t in ["CategoryShift","HighCPP","BurnRateRisk"]:
                st.append({"project_no.": r["project_no."], "S-Code": r["S-Code"], "anomaly_type": t, "last_alert_date": args.date})
        state = pd.DataFrame(st)
        out = Path(args.outdir); out.mkdir(parents=True, exist_ok=True)
        p = out/"anomaly_state.csv"
        state.to_csv(p, index=False, encoding="utf-8-sig")
        print(f"✅ Seeded state -> {p}")

    if __name__=="__main__":
        main()
    ''').lstrip()
    write_file(base/"seed_anomaly_state.py", seed_anomaly_state_py)

    # ======================== proto_dashboard_streamlit.py ========================
    proto_dashboard_streamlit_py = dedent(r'''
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
    ''').lstrip()
    write_file(base/"proto_dashboard_streamlit.py", proto_dashboard_streamlit_py)

    print("✅ All files written.")
    print(f"Next: cd {base} && python3 etl_with_features.py")

if __name__=="__main__":
    main()
