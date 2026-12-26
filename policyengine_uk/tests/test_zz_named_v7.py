"""Throwaway: named households, printed."""
import pytest
from policyengine_uk import Simulation

e, s, pp, ec, pen = "employment_income", "self_employment_income", "personal_pension_contributions", "employee_pension_contributions", "private_pension_income"
sav, div, rent, exp = "savings_interest_income", "dividend_income", "property_income", "employment_expenses"
F = "files_tax_return"
ONE = [
    ("T pension", 2025, 1, {e: 26000, pen: 60000}), ("T 4000pp", 2025, 2, {s: 35000, pp: 4000}), ("T 60000pp", 2025, 1, {s: 100000, pp: 60000}),
    ("T sav9000", 2025, 1, {e: 40000, sav: 9000}), ("T 2027", 2027, 1, {e: 30000}), ("T PG", 2027, 6, {e: 21120}), ("T both", 2026, 5, {e: 20000, s: 20000, pp: 4000}),
    ("T exp3000", 2026, 5, {e: 30000, exp: 3000}), ("T sacrifice", 2029, 2, {e: 30000, "pension_contributions_via_salary_sacrifice": 6000}),
    ("T 60k", 2025, 2, {e: 60000, s: 1500, pp: 20000}), ("T 60k no profit", 2025, 2, {e: 60000, pp: 20000}), ("T 40k", 2025, 2, {e: 40000, s: 1500, ec: 4000}),
    ("T loss", 2025, 2, {e: 40000, "trading_loss": 10000}), ("T jsa", 2026, 5, {s: 30000, "jsa_contrib_reported": -500}), ("T jsa div", 2026, 5, {s: 30000, "jsa_contrib_reported": -500, div: 2100}),
    ("U rent", 2025, 2, {e: 20000, rent: 60000}), ("U trader", 2025, 2, {s: 43470}), ("U 2500", 2026, 5, {e: 40000, rent: 2500}), ("U 2501", 2026, 5, {e: 40000, rent: 2501}),
    ("U 9999", 2026, 5, {e: 40000, sav: 9999}), ("U 10000", 2026, 5, {e: 40000, sav: 10000}), ("U entered", 2025, 2, {e: 20000, pen: 30000, F: True}), ("U not", 2025, 2, {e: 20000, pen: 30000}),
    ("G giving", 2026, 5, {e: 30000, "payroll_giving": 1000, s: 10000}),
    # work expenses over 2,500: a return until 2027-28
    ("X1", 2025, 1, {e: 40000, exp: 3000, pen: 20000}), ("X1 entered", 2025, 1, {e: 40000, exp: 3000, pen: 20000, F: True}), ("X2 2500", 2025, 1, {e: 40000, exp: 2500, pen: 20000}),
    ("X3", 2026, 5, {e: 40000, exp: 2501, sav: 6000}), ("X4", 2025, 2, {e: 45000, exp: 4000, rent: 2400}), ("X5 2018", 2018, 1, {e: 35000, exp: 5000, pen: 8000}), ("X6 2028", 2028, 1, {e: 40000, exp: 3000, pen: 20000}),
    # over the pension annual allowance
    ("A1", 2025, 1, {e: 80000, "employer_pension_contributions": 65000, sav: 5000}), ("A2", 2025, 1, {e: 80000, "employer_pension_contributions": 60000, sav: 5000}),
    ("D 6+6", 2026, 5, {e: 40000, sav: 6000, div: 6000}), ("ANI", 2025, 1, {"adjusted_net_income": 40000}), ("2014", 2014, 1, {e: 40000, pen: 5000}),
]
PLAN = {1: "PLAN_1", 2: "PLAN_2", 4: "PLAN_4", 5: "PLAN_5", 6: "POSTGRADUATE"}


def test_named():
    out = []
    for label, y, plan, inputs in ONE:
        got = []
        for extra in ({}, {"other": 1}):
            people = {"a": {"age": {y: 38}, "student_loan_plan": {y: PLAN[plan]}, **{k: {y: v} for k, v in inputs.items()}}}
            if extra:
                people["b"] = {"age": {y: 38}, "student_loan_plan": {y: "PLAN_2"}, s: {y: 43470}}
            try:
                g = {"x": {"members": list(people)}}
                sim = Simulation(situation={"people": people, "benunits": g, "households": g})
                got.append([round(float(v), 2) for v in sim.calculate("student_loan_repayment", y)])
            except Exception as error:
                got.append(type(error).__name__ + str(error)[:60])
        out.append(f"@N {label} {y}: {got}")
    # one parent, one child, Child Benefit
    for y, wage, d in ((2023, 55000, 5000), (2024, 75000, 5000)):
        P = {"a": {"age": {y: 38}, "student_loan_plan": {y: "PLAN_1"}, e: {y: wage}, div: {y: d}}, "k": {"age": {y: 5}}}
        g = {"x": {"members": ["a", "k"]}}
        out.append(f"@N child {y}: {Simulation(situation=dict(people=P, benunits=g, households=g)).calculate('student_loan_repayment', y).tolist()}")
    pytest.fail("\n" + "\n".join(out), pytrace=False)
