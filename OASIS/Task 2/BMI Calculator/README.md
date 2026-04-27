# 🌸 BMI Pro — Python Precision Wellness Tracker

## How to Run

```bash
cd bmi_pro_app
pip install -r requirements.txt
python run.py
```

Then open: **http://localhost:5050**

## File Structure

```
bmi_pro_app/
├── bmi_engine.py      ← All Python computations (NumPy + SciPy)
├── app.py             ← Flask REST API server
├── run.py             ← One-click launcher
├── requirements.txt
├── static/
│   └── index.html     ← Beautiful pink UI
└── data/
    └── history.json   ← Persistent BMI history (auto-created)
```

## What's computed in Python (bmi_engine.py)

| Feature | Libraries | Formulas Used |
|---|---|---|
| BMI | NumPy | WHO standard |
| BMI Category | — | WHO adult + paediatric (9 classes) |
| Body Fat % | NumPy | Deurenberg (1991), Jackson-Pollock (1978), CUN-BAE (Navarra) — ensemble mean ± SD, 95% CI |
| Ideal Body Weight | NumPy | Devine (1974), Robinson (1983), Miller (1983), Hamwi (1964) — ensemble |
| BMR | NumPy | Mifflin-St Jeor (1990), Harris-Benedict (Roza 1984), Katch-McArdle |
| TDEE | — | BMR × activity factor |
| Calorie Targets | — | 6 targets (mild loss → gain) |
| Lean / Fat Mass | NumPy | From ensemble BF% |
| Waist-to-Height | — | WHO cardiometabolic classification |
| Trend Analysis | SciPy | Linear regression, R², p-value, moving average, z-score, prediction |
| History | JSON | Persistent local file storage |
