"""
HR Analytics - Synthetic Data Generator
----------------------------------------
Generates a realistic, internally-consistent workforce dataset
(employees, attrition history, recruitment pipeline, live pulse events)
entirely offline -- no external data files required.
"""
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)
np.random.seed(42)

DEPARTMENTS = {
    "Engineering": ["Software Engineer", "Senior Engineer", "Tech Lead", "QA Engineer", "DevOps Engineer", "Engineering Manager"],
    "Sales": ["Sales Executive", "Account Manager", "Sales Manager", "Business Development Rep", "Regional Sales Head"],
    "Marketing": ["Marketing Executive", "Content Strategist", "SEO Specialist", "Brand Manager", "Marketing Manager"],
    "HR": ["HR Executive", "Talent Acquisition Specialist", "HR Business Partner", "HR Manager", "L&D Specialist"],
    "Finance": ["Financial Analyst", "Accountant", "Finance Manager", "Payroll Specialist", "Controller"],
    "Operations": ["Operations Executive", "Process Analyst", "Operations Manager", "Logistics Coordinator"],
    "Customer Support": ["Support Associate", "Support Team Lead", "Customer Success Manager"],
    "Product": ["Product Analyst", "Product Manager", "Senior Product Manager", "UX Designer"],
    "IT": ["System Administrator", "IT Support Engineer", "IT Manager", "Data Analyst"],
    "Legal": ["Legal Associate", "Compliance Officer", "Legal Counsel"],
}

LOCATIONS = ["Ahmedabad", "Bengaluru", "Mumbai", "Pune", "Delhi NCR", "Hyderabad", "Chennai", "Remote"]
EDUCATION = ["High School", "Bachelor's", "Master's", "PhD"]
MARITAL = ["Single", "Married", "Divorced"]
GENDERS = ["Male", "Female", "Other"]
PERF_RATINGS = [1, 2, 3, 4, 5]
ATTRITION_REASONS = ["Better Opportunity", "Compensation", "Relocation", "Higher Studies", "Work-Life Balance",
                      "Manager Issues", "Health", "Career Growth", "Retirement", "Terminated - Performance"]
RECRUITMENT_SOURCES = ["LinkedIn", "Referral", "Naukri", "Campus Hiring", "Job Portal", "Agency", "Walk-in", "Internal Transfer"]
TRAINING_PROGRAMS = ["Leadership 101", "Technical Upskilling", "Communication Skills", "Compliance Training",
                     "Diversity & Inclusion", "Project Management", "Data Literacy"]

N_EMPLOYEES = 2600
TODAY = datetime(2026, 7, 3)


def _weighted_choice(options, weights):
    return random.choices(options, weights=weights, k=1)[0]


def generate_employees(n=N_EMPLOYEES):
    rows = []
    dept_names = list(DEPARTMENTS.keys())
    dept_weights = [22, 16, 10, 7, 9, 8, 9, 7, 7, 5]

    for i in range(1, n + 1):
        emp_id = f"EMP{10000 + i}"
        gender = _weighted_choice(GENDERS, [48, 48, 4])
        first = fake.first_name_male() if gender == "Male" else (fake.first_name_female() if gender == "Female" else fake.first_name())
        last = fake.last_name()
        name = f"{first} {last}"

        dept = _weighted_choice(dept_names, dept_weights)
        role = random.choice(DEPARTMENTS[dept])
        seniority_bonus = 0
        for kw in ["Senior", "Lead", "Manager", "Head", "Controller"]:
            if kw in role:
                seniority_bonus = 6

        age = int(np.clip(np.random.normal(31 + seniority_bonus, 6.5), 21, 60))
        tenure_years = round(min(np.random.exponential(2.6) + 0.1, age - 20), 2)
        hire_date = TODAY - timedelta(days=int(tenure_years * 365.25))

        education = _weighted_choice(EDUCATION, [5, 45, 42, 8])
        marital = _weighted_choice(MARITAL, [45, 48, 7])
        location = random.choice(LOCATIONS)

        base_by_dept = {"Engineering": 950000, "Sales": 650000, "Marketing": 620000, "HR": 580000,
                         "Finance": 700000, "Operations": 560000, "Customer Support": 480000,
                         "Product": 1050000, "IT": 700000, "Legal": 900000}
        salary = base_by_dept[dept] * (1 + seniority_bonus / 10) * (1 + tenure_years * 0.035)
        salary = int(np.clip(np.random.normal(salary, salary * 0.14), 250000, 6500000))
        # slight unexplained gender pay gap for realism/analysis purposes
        if gender == "Female":
            salary = int(salary * np.random.normal(0.96, 0.03))

        performance = _weighted_choice(PERF_RATINGS, [4, 14, 42, 30, 10])
        engagement_score = round(float(np.clip(np.random.normal(6.8 - (performance < 3) * 1.2, 1.6), 1, 10)), 1)
        satisfaction_score = round(float(np.clip(np.random.normal(engagement_score - 0.3, 1.1), 1, 10)), 1)
        work_life_balance = random.randint(1, 5)
        overtime = _weighted_choice(["Yes", "No"], [28, 72])
        remote_ratio = random.choice([0, 20, 40, 60, 80, 100])
        trainings_last_year = np.random.poisson(1.8)
        promotions = 1 if (tenure_years > 2 and random.random() < 0.28) else 0
        manager_id = f"EMP{10000 + random.randint(1, max(1, i - 1))}" if i > 30 else "EMP10000"

        # Attrition probability model (heuristic, believable)
        risk = 0.05
        risk += 0.10 if satisfaction_score < 4 else 0
        risk += 0.08 if engagement_score < 4 else 0
        risk += 0.07 if overtime == "Yes" else 0
        risk += 0.06 if work_life_balance <= 2 else 0
        risk += 0.05 if performance <= 2 else 0
        risk += 0.05 if tenure_years < 1 else 0
        risk -= 0.05 if promotions else 0
        risk -= 0.04 if remote_ratio >= 40 else 0
        risk = float(np.clip(risk, 0.02, 0.85))

        tenure_days = max(int(tenure_years * 365.25), 1)
        is_active = random.random() > risk * 1.9  # calibrated so overall attrition lands ~15-18%
        exit_date = None
        exit_reason = None
        if not is_active:
            exit_days_ago = random.randint(1, min(700, tenure_days))
            exit_date = TODAY - timedelta(days=exit_days_ago)
            exit_reason = _weighted_choice(ATTRITION_REASONS, [18, 16, 8, 9, 14, 10, 6, 12, 4, 3])

        rows.append({
            "employee_id": emp_id, "name": name, "gender": gender, "age": age,
            "department": dept, "role": role, "location": location,
            "education": education, "marital_status": marital,
            "hire_date": hire_date.date().isoformat(),
            "tenure_years": round(tenure_years, 2),
            "salary": salary,
            "performance_rating": performance,
            "engagement_score": engagement_score,
            "satisfaction_score": satisfaction_score,
            "work_life_balance": work_life_balance,
            "overtime": overtime,
            "remote_ratio": remote_ratio,
            "trainings_last_year": int(trainings_last_year),
            "promotions": promotions,
            "manager_id": manager_id,
            "attrition_risk": round(risk, 3),
            "is_active": is_active,
            "exit_date": exit_date.date().isoformat() if exit_date else None,
            "exit_reason": exit_reason,
            "recruitment_source": _weighted_choice(RECRUITMENT_SOURCES, [22, 20, 15, 10, 12, 8, 5, 8]),
        })

    df = pd.DataFrame(rows)
    return df


def generate_recruitment_pipeline(n=180):
    stages = ["Applied", "Screened", "Interviewed", "Offer Extended", "Hired", "Rejected", "Withdrawn"]
    rows = []
    dept_names = list(DEPARTMENTS.keys())
    for i in range(1, n + 1):
        dept = random.choice(dept_names)
        role = random.choice(DEPARTMENTS[dept])
        applied = TODAY - timedelta(days=random.randint(1, 120))
        stage = _weighted_choice(stages, [10, 18, 22, 12, 18, 16, 4])
        time_to_fill = random.randint(12, 65)
        rows.append({
            "req_id": f"REQ{2000+i}",
            "department": dept, "role": role,
            "applied_date": applied.date().isoformat(),
            "stage": stage,
            "source": _weighted_choice(RECRUITMENT_SOURCES, [22, 20, 15, 10, 12, 8, 5, 8]),
            "time_to_fill_days": time_to_fill,
            "experience_level": random.choice(["Entry", "Mid", "Senior", "Lead"]),
        })
    return pd.DataFrame(rows)


def generate_monthly_trend(months=24):
    rows = []
    base_headcount = 2100
    for m in range(months, 0, -1):
        month_date = (TODAY.replace(day=1) - timedelta(days=30 * m))
        hires = np.random.poisson(28)
        exits = np.random.poisson(22)
        base_headcount += hires - exits
        rows.append({
            "month": month_date.strftime("%Y-%m"),
            "headcount": base_headcount,
            "hires": int(hires),
            "exits": int(exits),
            "attrition_rate": round(exits / max(base_headcount, 1) * 100, 2),
            "avg_engagement": round(float(np.clip(np.random.normal(7.0, 0.4), 4, 9.5)), 2),
            "avg_satisfaction": round(float(np.clip(np.random.normal(6.8, 0.45), 4, 9.5)), 2),
            "open_positions": int(np.random.poisson(35)),
        })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = generate_employees()
    print(df.shape)
    print(df.head())
    print("Attrition rate:", round((~df.is_active).mean() * 100, 2), "%")
