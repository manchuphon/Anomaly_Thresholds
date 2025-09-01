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
