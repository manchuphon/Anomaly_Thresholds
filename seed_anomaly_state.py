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
