# build_thresholds_auto.py
# -*- coding: utf-8 -*-
"""
Auto-build GLOBAL thresholds for 3 logics:
- CategoryShift (category_shift_score + dominance_margin)
- HighCPP       (cpp_zscore OR cpp_dev_pct with PG Submit min)
- BurnRateRisk  (burn_rate OR burn_gap (quantile) OR tte_gap OR burn_rate_delta)

Supports two modes:
A) Quantile-based (old flags: --cat_q, --cpp_z_q, --cpp_dev_q, --burn_rate_q, --burn_gap_q)
B) Target-rate auto-fit (new flags: --target_rate, --mix 0.4,0.3,0.3)

Usage examples:
  # Quantile mode (compatible with your current script)
  python3 build_thresholds_auto.py \
    --daily processed_data/data3/project_features_daily.csv \
    --out   thresholds.csv \
    --cat_q 0.98 --cpp_z_q 0.98 --cpp_dev_q 0.95 \
    --burn_rate_q 0.95 --burn_gap_q 0.96 \
    --dom_margin_min 0.18 --min_actual_dom 100000 --pg_min 80000 \
    --tte_gap_th -0.30 --br_delta_th 0.06

  # Target-rate mode (what you tried)
  python3 build_thresholds_auto.py \
    --daily processed_data/data3/project_features_daily.csv \
    --out   thresholds.csv \
    --target_rate 0.02 \
    --mix 0.4,0.3,0.3 \
    --min_actual_dom 100000 \
    --pg_min 80000
"""
import argparse
import logging
import os
import sys
import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)

REQUIRED_COLS = [
    "project_no.", "Date", "S-Code",
    # category shift
    "category_shift_score", "dominance_margin", "Total Actual",
    # cpp
    "cpp_zscore", "cpp_dev_pct", "PG Submit",
    # burn
    "burn_rate", "burn_gap", "tte_gap_pct", "burn_rate_delta"
]

def _load_daily(path: str) -> pd.DataFrame:
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    df = pd.read_csv(path, encoding="utf-8-sig", parse_dates=["Date"])
    # drop dup columns if any
    if df.columns.duplicated().any():
        df = df.loc[:, ~df.columns.duplicated()]
    # guard missing numeric
    for c in REQUIRED_COLS:
        if c in df.columns:
            if df[c].dtype == "O":
                # attempt numeric if should be numeric
                if c not in ["project_no.", "Date", "S-Code"]:
                    df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.replace([np.inf, -np.inf], np.nan)
    return df

def _ensure_cols(df: pd.DataFrame):
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise KeyError(f"[daily] missing required columns: {missing}")

def _q(series: pd.Series, quantile: float, default: float = None) -> float:
    s = series.dropna()
    if len(s) == 0:
        return default if default is not None else 0.0
    quantile = min(max(quantile, 0.0), 1.0)
    return float(s.quantile(quantile))

def _auto_quantile_for_target(n_eligible: int, desired_count: int) -> float:
    """Return quantile q so that ~ (1-q)*n_eligible ~= desired_count."""
    if n_eligible <= 0 or desired_count <= 0:
        return 0.999  # very high quantile -> very strict
    ratio = 1.0 - (desired_count / max(n_eligible, 1))
    # clamp to [0.50, 0.999] to avoid extreme
    return float(np.clip(ratio, 0.50, 0.999))

def _simulate_alerts(df: pd.DataFrame, th: dict) -> dict:
    """Rough simulation of alert counts using the same idea as realtime detector."""
    # numeric threshold for burn_gap by its global quantile
    gap_th_val = _q(df["burn_gap"], th["burn_gap_quantile"], default=1.0)

    cond_cs = (
        (df["category_shift_score"] >= th["category_shift_score_th"]) &
        (df["dominance_margin"]     >= th["dominance_margin_min"]) &
        (df["Total Actual"]         >= th["min_total_actual_for_dom"])
    )

    cond_cpp = (
        (df["PG Submit"] >= th["pg_submit_min"]) &
        (
            (df["cpp_zscore"]   >= th["cpp_zscore_min"]) |
            (df["cpp_dev_pct"]  >= th["cpp_dev_pct_thr"])
        )
    )

    cond_br = (
        (df["burn_rate"]      >= th["burn_rate_th"]) |
        (df["burn_gap"]       >= gap_th_val) |
        (df["tte_gap_pct"]    <= th["tte_gap_pct_th"]) |
        (df["burn_rate_delta"]>= th["burn_rate_delta_th"])
    )

    return {
        "CategoryShift": int(cond_cs.sum()),
        "HighCPP":       int(cond_cpp.sum()),
        "BurnRateRisk":  int(cond_br.sum()),
        "Union":         int((cond_cs | cond_cpp | cond_br).sum())
    }

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--daily", required=True, help="path to project_features_daily.csv")
    p.add_argument("--out",   required=True, help="output thresholds.csv")

    # ---- Mode A: quantile-based (legacy flags, all optional) ----
    p.add_argument("--cat_q",        type=float, default=None, help="quantile for category_shift_score")
    p.add_argument("--cpp_z_q",      type=float, default=None, help="quantile for cpp_zscore")
    p.add_argument("--cpp_dev_q",    type=float, default=None, help="quantile for cpp_dev_pct")
    p.add_argument("--burn_rate_q",  type=float, default=None, help="quantile for burn_rate")
    p.add_argument("--burn_gap_q",   type=float, default=None, help="quantile for burn_gap (stored AS quantile)")

    p.add_argument("--dom_margin_min", type=float, default=0.18)
    p.add_argument("--min_actual_dom", type=float, default=100000.0)
    p.add_argument("--pg_min",         type=float, default=80000.0)
    p.add_argument("--tte_gap_th",     type=float, default=-0.30)
    p.add_argument("--br_delta_th",    type=float, default=0.06)

    # ---- Mode B: target-rate ----
    p.add_argument("--target_rate", type=float, default=None,
                   help="overall target alert rate (0.0~0.2 typical). If set -> enable auto-fit mode.")
    p.add_argument("--mix", type=str, default=None,
                   help="comma weights for CategoryShift,HighCPP,BurnRateRisk e.g. 0.4,0.3,0.3 (sum≈1). Used with --target_rate.")

    args = p.parse_args()

    df = _load_daily(args.daily)
    _ensure_cols(df)

    # basic guards
    df = df.copy()
    df["Total Actual"] = pd.to_numeric(df["Total Actual"], errors="coerce").fillna(0.0)
    df["PG Submit"]    = pd.to_numeric(df["PG Submit"], errors="coerce").fillna(0.0)

    # ----------------- Mode B: target-rate auto-fit -----------------
    if args.target_rate is not None:
        if args.mix is None:
            logging.warning("target_rate specified but no --mix given; defaulting to 0.4,0.3,0.3")
            mix = [0.4, 0.3, 0.3]
        else:
            try:
                mix = [float(x.strip()) for x in args.mix.split(",")]
            except Exception:
                raise ValueError("--mix must be like 0.4,0.3,0.3")
            if len(mix) != 3:
                raise ValueError("--mix must have exactly 3 numbers")
            s = sum(mix)
            if s <= 0:
                raise ValueError("--mix sum must be > 0")
            mix = [m / s for m in mix]  # normalize

        N = len(df)
        target_total = int(round(N * args.target_rate))
        tgt_cs = int(round(target_total * mix[0]))
        tgt_cpp = int(round(target_total * mix[1]))
        tgt_br = int(round(target_total * mix[2]))
        logging.info(f"rows={N:,} | target alerts≈{target_total} -> CS:{tgt_cs} CPP:{tgt_cpp} BR:{tgt_br}")

        # CategoryShift auto q
        mask_cs = (df["Total Actual"] >= args.min_actual_dom)
        n_cs = int(mask_cs.sum())
        cs_q = _auto_quantile_for_target(n_cs, tgt_cs)
        cat_th = _q(df.loc[mask_cs, "category_shift_score"], cs_q, default=1.0)

        # CPP auto q (we use zscore primary)
        mask_cpp = (df["PG Submit"] >= args.pg_min)
        n_cpp = int(mask_cpp.sum())
        cpp_z_q = _auto_quantile_for_target(n_cpp, tgt_cpp)
        z_th = _q(df.loc[mask_cpp, "cpp_zscore"], cpp_z_q, default=3.0)
        # cpp_dev as backup: set around 0.2 if little data
        cpp_dev_q = _auto_quantile_for_target(n_cpp, max(int(tgt_cpp*0.3), 1))
        dev_th = _q(df.loc[mask_cpp, "cpp_dev_pct"], cpp_dev_q, default=0.2)

        # BurnRate auto q
        mask_br = df["burn_rate"].notna()
        n_br = int(mask_br.sum())
        br_q = _auto_quantile_for_target(n_br, tgt_br)
        br_th = _q(df.loc[mask_br, "burn_rate"], br_q, default=0.90)
        # store quantile for burn_gap
        gap_q = 0.96  # stable default; quantile itself is stored, not value

        thresholds = {
            "project_no.": "GLOBAL",
            "category_shift_score_th": round(cat_th, 4),
            "dominance_margin_min":   float(args.dom_margin_min),
            "min_total_actual_for_dom": float(args.min_actual_dom),
            "cpp_zscore_min":         round(z_th, 2),
            "cpp_dev_pct_thr":        round(dev_th, 2),
            "pg_submit_min":          float(args.pg_min),
            "burn_rate_th":           round(br_th, 2),
            "burn_gap_quantile":      float(gap_q),
            "tte_gap_pct_th":         float(args.tte_gap_th),
            "burn_rate_delta_th":     float(args.br_delta_th),
            "version":                "GLOBAL-AUTO"
        }

        # simulate
        sim = _simulate_alerts(df, thresholds)
        logging.info("==== GLOBAL thresholds written ====")
        logging.info(thresholds)
        logging.info("==== Expected Alerts (simulation on current data) ====")
        logging.info(f"CategoryShift: {sim['CategoryShift']:,} (target≈{tgt_cs})")
        logging.info(f"HighCPP      : {sim['HighCPP']:,} (target≈{tgt_cpp})")
        logging.info(f"BurnRateRisk : {sim['BurnRateRisk']:,} (target≈{tgt_br})")
        logging.info(f"Union Alerts : {sim['Union']:,} (overall target≈{target_total})")

    # ----------------- Mode A: quantile-based -----------------
    else:
        # set sensible defaults if not provided
        cat_q       = 0.98 if args.cat_q is None else args.cat_q
        cpp_z_q     = 0.98 if args.cpp_z_q is None else args.cpp_z_q
        cpp_dev_q   = 0.95 if args.cpp_dev_q is None else args.cpp_dev_q
        burn_rate_q = 0.95 if args.burn_rate_q is None else args.burn_rate_q
        burn_gap_q  = 0.96 if args.burn_gap_q is None else args.burn_gap_q

        cat_th = _q(df["category_shift_score"], cat_q, default=1.0)
        z_th   = _q(df["cpp_zscore"],           cpp_z_q, default=3.0)
        dev_th = _q(df["cpp_dev_pct"],          cpp_dev_q, default=0.2)
        br_th  = _q(df["burn_rate"],            burn_rate_q, default=0.90)

        thresholds = {
            "project_no.": "GLOBAL",
            "category_shift_score_th": round(cat_th, 4),
            "dominance_margin_min":   float(args.dom_margin_min),
            "min_total_actual_for_dom": float(args.min_actual_dom),
            "cpp_zscore_min":         round(z_th, 2),
            "cpp_dev_pct_thr":        round(dev_th, 2),
            "pg_submit_min":          float(args.pg_min),
            "burn_rate_th":           round(br_th, 2),
            "burn_gap_quantile":      float(burn_gap_q),
            "tte_gap_pct_th":         float(args.tte_gap_th),
            "burn_rate_delta_th":     float(args.br_delta_th),
            "version":                "GLOBAL-PLT1"
        }

        sim = _simulate_alerts(df, thresholds)
        logging.info("==== GLOBAL thresholds written ====")
        logging.info(thresholds)
        logging.info("==== Expected Alerts (simulation on current data) ====")
        logging.info(f"CategoryShift: {sim['CategoryShift']:,}")
        logging.info(f"HighCPP      : {sim['HighCPP']:,}")
        logging.info(f"BurnRateRisk : {sim['BurnRateRisk']:,}")
        logging.info(f"Union Alerts : {sim['Union']:,}")

    # write CSV
    out = args.out
    # if file exists and has other project rows, we’ll keep only GLOBAL row (as per your “all projects use the same thresholds”)
    th_df = pd.DataFrame([thresholds])
    th_df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"✅ thresholds.csv saved -> {os.path.abspath(out)}")

if __name__ == "__main__":
    main()
