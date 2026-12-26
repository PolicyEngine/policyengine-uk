"""Throwaway: the households of the description, before and after."""
import numpy as np, pytest
from policyengine_uk import Simulation


def one(year, **p):
    s = {"people": {"a": {k: {year: v} for k, v in {"age": 38, **p}.items()}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {year: "LONDON"}}}}
    return round(float(Simulation(situation=s).calculate("student_loan_repayment", year)[0]), 2)


CH = "owned_company_intermediary_earnings_chapter"
ROWS = dict(
    expenses=(2025, dict(student_loan_plan="PLAN_1", employment_income=40000, employment_expenses=3000, private_pension_income=20000)),
    exp2500=(2026, dict(student_loan_plan="PLAN_5", employment_income=40000, employment_expenses=2500, savings_interest_income=6000)),
    exp2501=(2026, dict(student_loan_plan="PLAN_5", employment_income=40000, employment_expenses=2501, savings_interest_income=6000)),
    exp2028=(2028, dict(student_loan_plan="PLAN_5", employment_income=40000, employment_expenses=2501, savings_interest_income=6000)),
    exp2018=(2018, dict(student_loan_plan="PLAN_1", employment_income=35000, employment_expenses=5000, private_pension_income=8000)),
    charge65=(2025, dict(student_loan_plan="PLAN_1", employment_income=80000, employer_pension_contributions=65000, savings_interest_income=5000)),
    charge60=(2025, dict(student_loan_plan="PLAN_1", employment_income=80000, employer_pension_contributions=60000, savings_interest_income=5000)),
    receipts=(2025, dict(student_loan_plan="PLAN_1", employment_income=40000, self_employment_gross_receipts=6000, private_pension_income=20000)),
    receipts1000=(2025, dict(student_loan_plan="PLAN_1", employment_income=40000, self_employment_gross_receipts=1000, private_pension_income=20000)),
    offpayroll=(2025, dict(student_loan_plan="PLAN_1", employment_income=40000, savings_interest_income=5000, **{CH: "CHAPTER_10"})),
    offpayroll_ras=(2025, dict(student_loan_plan="PLAN_2", employment_income=40000, personal_pension_contributions=4000, **{CH: "CHAPTER_10"})),
    income2022=(2022, dict(student_loan_plan="PLAN_1", employment_income=96000, savings_interest_income=5000, employment_expenses=2000)),
    pension2015=(2015, dict(student_loan_plan="PLAN_1", age=70, state_pension=12000, savings_interest_income=8000)),
    exp2025plan5=(2026, dict(student_loan_plan="PLAN_5", employment_income=30000, employment_expenses=3000)),
)


def test_rows():
    pytest.fail("\n" + "\n".join(f"@N {k} {one(y, **p)}" for k, (y, p) in ROWS.items()), pytrace=False)
