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
