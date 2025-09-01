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
