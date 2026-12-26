"""Throwaway: the households of the description, before and after."""
import numpy as np, pytest
from policyengine_uk import Simulation


def one(year, **p):
    s = {"people": {"a": {k: {year: v} for k, v in {"age": 38, **p}.items()}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {year: "LONDON"}}}}
    return round(float(Simulation(situation=s).calculate("student_loan_repayment", year)[0]), 2)


CH = "owned_company_intermediary_earnings_chapter"
L = "student_loan_plan"; E = "employment_income"
ROWS = dict(
    jobs_loss=(2025, {L: "PLAN_2", E: 40000, "trading_loss": 10000}),
    chapter10=(2025, {L: "PLAN_2", E: 60000, "personal_pension_contributions": 20000, CH: "CHAPTER_10"}),
    bonus=(2025, {L: "PLAN_2", E: 33000}),
    course=(2025, {L: "PLAN_2", E: 40000, "employment_expenses": 2000}),
    unseen=(2025, {L: "PLAN_2", E: 20000, "private_pension_income": 30000}),
    rent2026=(2026, {L: "PLAN_5", E: 40000, "property_income": 2400, "miscellaneous_income": 2400}),
    rent2016=(2016, {L: "PLAN_1", E: 40000, "property_income": 1500, "miscellaneous_income": 1500}),
    rent1249=(2026, {L: "PLAN_5", E: 40000, "property_income": 1250, "miscellaneous_income": 1249}),
    rent1250=(2026, {L: "PLAN_5", E: 40000, "property_income": 1250, "miscellaneous_income": 1250}),
    rent2025=(2025, {L: "PLAN_2", E: 40000, "property_income": 2400, "miscellaneous_income": 2400}),
    job60=(2026, {L: "PLAN_2", E: 60000}),
    pens2026=(2026, {L: "PLAN_2", E: 20000, "private_pension_income": 30000}),
)


def test_rows():
    pytest.fail("\n" + "\n".join(f"@N {k} {one(y, **p)}" for k, (y, p) in ROWS.items()), pytrace=False)
