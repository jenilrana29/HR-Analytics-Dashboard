# Pulse — HR Analytics Command Center

A full, ready-to-use HR Analytics dashboard built with **Python (Flask)**, **Pandas**,
**Chart.js**, and a simulated **real-time data feed**. No external database or API keys needed, everything runs offline.

## What's inside

- **2,600-row synthetic employee dataset** generated on startup (department, role,
  location, salary, tenure, performance, engagement, satisfaction, education,
  attrition status/reason, and more) — internally consistent (e.g. higher risk
  scores → higher chance of having exited).
- **8 dashboard sections**:
  1. **Overview** — headcount, attrition rate, avg salary/tenure/engagement, 24-month trend charts
  2. **Attrition Analysis** — attrition by department/age/tenure, exit reasons, top 25 predicted high-risk employees (heuristic risk score)
  3. **Diversity & Inclusion** — gender mix by department, age & education distribution, gender pay-gap chart
  4. **Performance** — rating distribution, promotion rate, avg rating by department, top performers table
  5. **Compensation** — payroll totals, salary by department, salary bands, top-paid roles
  6. **Recruitment** — hiring funnel, applications by source, open requisitions
  7. **Employee Directory** — searchable/sortable/paginated table with CSV export
  8. **Live Monitor** — simulated real-time feed (clock-ins, leave requests, tickets, applications) that updates every 3 seconds, plus a scrolling "mission control" ticker bar at the top of every page
- **Global filters** (department / location / gender) apply across every section.
- **CSV export** of the (filtered) employee dataset.

## Run it

```bash
cd hr_dashboard
pip install -r requirements.txt
python3 app.py
```

Then open **http://127.0.0.1:5000** in your browser.

## Project structure

```
hr_dashboard/
├── app.py                 # Flask app + all /api/* endpoints
├── data_generator.py      # Synthetic dataset generator (pandas/numpy/Faker)
├── requirements.txt
├── templates/
│   └── index.html         # Single-page dashboard shell
└── static/
    ├── css/style.css      # Design system (dark "command center" theme)
    └── js/dashboard.js    # Section routing, Chart.js rendering, live polling
```

## Notes

- The "real-time" feed is **simulated** with a background thread that mutates
  in-memory counters every 3 seconds — this is a common, honest way to demo
  real-time behavior without needing a live HRMS/biometric integration.
- The attrition-risk score is a **transparent heuristic model** (weighted rules on
  satisfaction, engagement, overtime, tenure, promotions) — not a trained ML model.
  If your course wants a real ML model, swap `attrition_risk` calculation in
  `data_generator.py` for a `scikit-learn` `LogisticRegression`/`RandomForestClassifier`
  trained on the same features — the dashboard code doesn't need to change.
- All data is synthetic and regenerates fresh (with a fixed random seed) every time
  the app starts — safe to demo without any real employee data.

## Extending it

- Swap the in-memory pandas DataFrame for a real database (Postgres/MySQL) by
  replacing the `EMP = generate_employees()` line with a query.
- Add authentication (Flask-Login) if this needs to be a multi-user tool.
- Add `/api/predict` with a trained scikit-learn model for genuine ML-based attrition prediction.
