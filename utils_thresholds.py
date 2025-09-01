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
