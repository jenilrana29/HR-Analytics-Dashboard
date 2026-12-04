import random
import time
import threading
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, render_template, send_file, Response

from data_generator import generate_employees, generate_recruitment_pipeline, generate_monthly_trend, TODAY

app = Flask(__name__)

# ---------------------------------------------------------------------------
# In-memory "database" -- generated once at startup, then live-mutated
# ---------------------------------------------------------------------------
EMP = generate_employees()
PIPELINE = generate_recruitment_pipeline()
TRENDS = generate_monthly_trend()

LIVE_LOCK = threading.Lock()
LIVE_STATE = {
    "clock_ins_today": random.randint(1800, 2000),
    "clock_outs_today": random.randint(200, 400),
    "on_leave_today": random.randint(60, 140),
    "open_tickets": random.randint(10, 40),
    "new_applications_today": random.randint(5, 25),
    "pending_approvals": random.randint(8, 30),
    "last_updated": datetime.now().isoformat(),
    "events": [],
}

EVENT_TEMPLATES = [
    "{name} clocked in - {dept}",
    "{name} submitted a leave request",
    "{name} completed '{training}' training",
    "New application received for {role} ({dept})",
    "{name} flagged as high attrition risk",
    "Offer extended for {role} position",
    "{name} received a performance review update",
    "{name} clocked out - {dept}",
]


def _tick_live_state():
    """Background thread: mutates live counters to simulate a real-time feed."""
    while True:
        with LIVE_LOCK:
            LIVE_STATE["clock_ins_today"] += random.randint(0, 3)
            LIVE_STATE["clock_outs_today"] += random.randint(0, 2)
            LIVE_STATE["on_leave_today"] = max(20, LIVE_STATE["on_leave_today"] + random.randint(-1, 1))
            LIVE_STATE["open_tickets"] = max(0, LIVE_STATE["open_tickets"] + random.randint(-2, 2))
            LIVE_STATE["new_applications_today"] += random.randint(0, 1)
            LIVE_STATE["pending_approvals"] = max(0, LIVE_STATE["pending_approvals"] + random.randint(-1, 2))
            LIVE_STATE["last_updated"] = datetime.now().isoformat()

            sample = EMP.sample(1).iloc[0]
            tmpl = random.choice(EVENT_TEMPLATES)
            text = tmpl.format(
                name=sample["name"], dept=sample["department"], role=sample["role"],
                training=random.choice(["Leadership 101", "Data Literacy", "Compliance Training"])
            )
            LIVE_STATE["events"].insert(0, {
                "text": text,
                "time": datetime.now().strftime("%H:%M:%S")
            })
            LIVE_STATE["events"] = LIVE_STATE["events"][:40]
        time.sleep(3)


threading.Thread(target=_tick_live_state, daemon=True).start()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def apply_filters(df):
    dept = request.args.get("department")
    location = request.args.get("location")
    gender = request.args.get("gender")
    status = request.args.get("status")  # active / exited / all

    if dept and dept != "all":
        df = df[df.department == dept]
    if location and location != "all":
        df = df[df.location == location]
    if gender and gender != "all":
        df = df[df.gender == gender]
    if status == "active":
        df = df[df.is_active]
    elif status == "exited":
        df = df[~df.is_active]
    return df


# ---------------------------------------------------------------------------
# Page routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template(
        "index.html",
        departments=sorted(EMP.department.unique().tolist()),
        locations=sorted(EMP.location.unique().tolist()),
        generated_at=TODAY.strftime("%d %b %Y"),
    )


# ---------------------------------------------------------------------------
# API: KPIs / Overview
# ---------------------------------------------------------------------------
@app.route("/api/kpis")
def api_kpis():
    df = apply_filters(EMP.copy())
    active = df[df.is_active]
    exited = df[~df.is_active]
    total = len(df)
    attrition_rate = round(len(exited) / total * 100, 2) if total else 0

    kpis = {
        "total_headcount": int(len(active)),
        "attrition_rate": attrition_rate,
        "avg_salary": int(active.salary.mean()) if len(active) else 0,
        "avg_tenure": round(active.tenure_years.mean(), 2) if len(active) else 0,
        "avg_engagement": round(active.engagement_score.mean(), 2) if len(active) else 0,
        "avg_satisfaction": round(active.satisfaction_score.mean(), 2) if len(active) else 0,
        "avg_performance": round(active.performance_rating.mean(), 2) if len(active) else 0,
        "high_risk_count": int((active.attrition_risk >= 0.35).sum()),
        "open_positions": int(TRENDS.iloc[-1].open_positions),
        "gender_ratio": {
            k: int(v) for k, v in active.gender.value_counts().to_dict().items()
        },
        "overtime_pct": round((active.overtime == "Yes").mean() * 100, 1) if len(active) else 0,
    }
    return jsonify(kpis)


@app.route("/api/trends")
def api_trends():
    return jsonify(TRENDS.to_dict(orient="records"))


# ---------------------------------------------------------------------------
# API: Attrition Analysis
# ---------------------------------------------------------------------------
@app.route("/api/attrition")
def api_attrition():
    df = apply_filters(EMP.copy())
    by_dept = (
        df.groupby("department")
        .apply(lambda g: round((~g.is_active).mean() * 100, 2))
        .reset_index(name="attrition_rate")
        .sort_values("attrition_rate", ascending=False)
    )
    exited = df[~df.is_active]
    by_reason = exited.exit_reason.value_counts().reset_index()
    by_reason.columns = ["reason", "count"]

    age_bins = [18, 25, 30, 35, 40, 50, 65]
    age_labels = ["18-25", "26-30", "31-35", "36-40", "41-50", "51+"]
    df["age_group"] = pd.cut(df.age, bins=age_bins, labels=age_labels)
    by_age = (
        df.groupby("age_group", observed=True)
        .apply(lambda g: round((~g.is_active).mean() * 100, 2))
        .reset_index(name="attrition_rate")
    )

    tenure_bins = [0, 1, 2, 4, 7, 100]
    tenure_labels = ["<1yr", "1-2yr", "2-4yr", "4-7yr", "7+yr"]
    df["tenure_group"] = pd.cut(df.tenure_years, bins=tenure_bins, labels=tenure_labels)
    by_tenure = (
        df.groupby("tenure_group", observed=True)
        .apply(lambda g: round((~g.is_active).mean() * 100, 2))
        .reset_index(name="attrition_rate")
    )

    return jsonify({
        "by_department": by_dept.to_dict(orient="records"),
        "by_reason": by_reason.to_dict(orient="records"),
        "by_age_group": by_age.to_dict(orient="records"),
        "by_tenure_group": by_tenure.to_dict(orient="records"),
    })


@app.route("/api/attrition-risk")
def api_attrition_risk():
    df = apply_filters(EMP.copy())
    active = df[df.is_active].sort_values("attrition_risk", ascending=False).head(25)
    cols = ["employee_id", "name", "department", "role", "tenure_years",
            "engagement_score", "satisfaction_score", "attrition_risk", "performance_rating"]
    return jsonify(active[cols].to_dict(orient="records"))


# ---------------------------------------------------------------------------
# API: Diversity & Inclusion
# ---------------------------------------------------------------------------
@app.route("/api/diversity")
def api_diversity():
    df = apply_filters(EMP.copy())
    active = df[df.is_active]

    gender_by_dept = (
        active.groupby(["department", "gender"]).size().reset_index(name="count")
    )
    education = active.education.value_counts().reset_index()
    education.columns = ["education", "count"]

    age_bins = [18, 25, 30, 35, 40, 50, 65]
    age_labels = ["18-25", "26-30", "31-35", "36-40", "41-50", "51+"]
    active = active.copy()
    active["age_group"] = pd.cut(active.age, bins=age_bins, labels=age_labels)
    age_dist = active.age_group.value_counts().sort_index().reset_index()
    age_dist.columns = ["age_group", "count"]

    pay_gap = (
        active.groupby(["department", "gender"])["salary"].mean().round(0).reset_index()
    )

    return jsonify({
        "gender_by_department": gender_by_dept.to_dict(orient="records"),
        "education_distribution": education.to_dict(orient="records"),
        "age_distribution": age_dist.to_dict(orient="records"),
        "pay_by_gender_dept": pay_gap.to_dict(orient="records"),
        "location_distribution": active.location.value_counts().reset_index(name="count").rename(columns={"index": "location"}).to_dict(orient="records"),
    })


# ---------------------------------------------------------------------------
# API: Performance
# ---------------------------------------------------------------------------
@app.route("/api/performance")
def api_performance():
    df = apply_filters(EMP.copy())
    active = df[df.is_active]

    rating_dist = active.performance_rating.value_counts().sort_index().reset_index()
    rating_dist.columns = ["rating", "count"]

    by_dept = active.groupby("department")["performance_rating"].mean().round(2).reset_index()
    engagement_vs_perf = active.groupby("performance_rating").agg(
        avg_engagement=("engagement_score", "mean"),
        avg_satisfaction=("satisfaction_score", "mean"),
    ).round(2).reset_index()

    top_performers = active[active.performance_rating >= 4].sort_values(
        ["performance_rating", "engagement_score"], ascending=False
    ).head(15)[["employee_id", "name", "department", "role", "performance_rating", "engagement_score", "tenure_years"]]

    promo_rate = round(active.promotions.mean() * 100, 1)

    return jsonify({
        "rating_distribution": rating_dist.to_dict(orient="records"),
        "avg_rating_by_department": by_dept.to_dict(orient="records"),
        "engagement_vs_performance": engagement_vs_perf.to_dict(orient="records"),
        "top_performers": top_performers.to_dict(orient="records"),
        "promotion_rate": promo_rate,
        "avg_trainings": round(active.trainings_last_year.mean(), 2),
    })


# ---------------------------------------------------------------------------
# API: Compensation
# ---------------------------------------------------------------------------
@app.route("/api/compensation")
def api_compensation():
    df = apply_filters(EMP.copy())
    active = df[df.is_active]

    by_dept = active.groupby("department")["salary"].agg(["mean", "median", "min", "max"]).round(0).reset_index()
    by_role = active.groupby(["department", "role"])["salary"].mean().round(0).reset_index().sort_values("salary", ascending=False).head(15)

    bins = [0, 400000, 700000, 1000000, 1500000, 2000000, 7000000]
    labels = ["<4L", "4-7L", "7-10L", "10-15L", "15-20L", "20L+"]
    active = active.copy()
    active["salary_band"] = pd.cut(active.salary, bins=bins, labels=labels)
    band_dist = active.salary_band.value_counts().sort_index().reset_index()
    band_dist.columns = ["band", "count"]

    gender_gap = active.groupby("gender")["salary"].mean().round(0).reset_index()

    return jsonify({
        "by_department": by_dept.to_dict(orient="records"),
        "top_paid_roles": by_role.to_dict(orient="records"),
        "salary_bands": band_dist.to_dict(orient="records"),
        "gender_pay": gender_gap.to_dict(orient="records"),
        "total_payroll_monthly": int(active.salary.sum() / 12),
    })


# ---------------------------------------------------------------------------
# API: Recruitment
# ---------------------------------------------------------------------------
@app.route("/api/recruitment")
def api_recruitment():
    df = PIPELINE.copy()
    dept = request.args.get("department")
    if dept and dept != "all":
        df = df[df.department == dept]

    by_stage = df.stage.value_counts().reset_index()
    by_stage.columns = ["stage", "count"]

    by_source = df.groupby("source").agg(
        applications=("req_id", "count"),
        avg_time_to_fill=("time_to_fill_days", "mean"),
    ).round(1).reset_index()

    by_dept = df.groupby("department").size().reset_index(name="open_reqs")

    funnel_order = ["Applied", "Screened", "Interviewed", "Offer Extended", "Hired"]
    funnel = [{"stage": s, "count": int((df.stage == s).sum())} for s in funnel_order]

    return jsonify({
        "by_stage": by_stage.to_dict(orient="records"),
        "by_source": by_source.to_dict(orient="records"),
        "by_department": by_dept.to_dict(orient="records"),
        "funnel": funnel,
        "avg_time_to_fill": round(df.time_to_fill_days.mean(), 1) if len(df) else 0,
    })


# ---------------------------------------------------------------------------
# API: Employee directory (search / filter / pagination / export)
# ---------------------------------------------------------------------------
@app.route("/api/employees")
def api_employees():
    df = apply_filters(EMP.copy())
    q = request.args.get("q", "").strip().lower()
    if q:
        df = df[
            df.name.str.lower().str.contains(q)
            | df.employee_id.str.lower().str.contains(q)
            | df.role.str.lower().str.contains(q)
        ]

    sort_by = request.args.get("sort_by", "employee_id")
    order = request.args.get("order", "asc")
    if sort_by in df.columns:
        df = df.sort_values(sort_by, ascending=(order == "asc"))

    page = int(request.args.get("page", 1))
    page_size = int(request.args.get("page_size", 15))
    total = len(df)
    start = (page - 1) * page_size
    page_df = df.iloc[start:start + page_size]

    cols = ["employee_id", "name", "gender", "age", "department", "role", "location",
            "tenure_years", "salary", "performance_rating", "engagement_score",
            "satisfaction_score", "is_active", "attrition_risk"]

    return jsonify({
        "total": total,
        "page": page,
        "page_size": page_size,
        "results": page_df[cols].to_dict(orient="records"),
    })


@app.route("/api/employees/export.csv")
def export_csv():
    df = apply_filters(EMP.copy())
    csv_data = df.to_csv(index=False)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=hr_employees_export.csv"},
    )


# ---------------------------------------------------------------------------
# API: Live / real-time pulse
# ---------------------------------------------------------------------------
@app.route("/api/live")
def api_live():
    with LIVE_LOCK:
        state = dict(LIVE_STATE)
    return jsonify(state)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
