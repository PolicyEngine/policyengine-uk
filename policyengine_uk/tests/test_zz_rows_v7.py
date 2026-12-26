"""Throwaway: named households, printed."""
import numpy as np, pytest
from policyengine_uk import Simulation
FILES = "student_loan_repaid_through_tax_return"
P1, P2, P4, P5, PG = ({"student_loan_plan": x} for x in ("PLAN_1", "PLAN_2", "PLAN_4", "PLAN_5", "POSTGRADUATE"))
E, S, OWN, WORK, SAC = "employment_income", "self_employment_income", "personal_pension_contributions", "employee_pension_contributions", "pension_contributions_via_salary_sacrifice"
ROWS = [
    ("fault", 2025, {**P1, E: 26000, "private_pension_income": 60000}),
    ("r1", 2025, {**P2, S: 35000, OWN: 4000}), ("r2", 2025, {**P1, S: 100000, OWN: 60000}),
    ("r3", 2025, {**P1, E: 40000, "savings_interest_income": 9000}), ("r4", 2027, {**P1, E: 30000}), ("r5", 2027, {**PG, E: 21120}),
    ("r6", 2026, {**P5, E: 20000, S: 20000, OWN: 4000}), ("r7", 2026, {**P5, E: 30000, "employment_expenses": 3000}),
    ("r8", 2029, {**P2, E: 30000, SAC: 6000}), ("r9", 2025, {**P2, E: 60000, S: 1500, OWN: 20000}), ("r10", 2025, {**P2, E: 60000, OWN: 20000}),
    ("r11", 2025, {**P2, E: 40000, S: 1500, WORK: 4000}), ("r12", 2025, {**P2, E: 40000, "trading_loss": 10000}),
    ("r13", 2026, {**P5, S: 30000, "jsa_contrib_reported": -500}), ("r14", 2026, {**P5, S: 30000, "jsa_contrib_reported": -500, "dividend_income": 2100}),
    ("rent", 2025, {**P2, E: 20000, "property_income": 60000}), ("rent files", 2025, {**P2, E: 20000, "property_income": 60000, FILES: True}),
    ("landlord", 2025, {**P2, "property_income": 60000}), ("only ANI", 2025, {**P2, "adjusted_net_income": 60000}), ("ANI files", 2025, {**P2, "adjusted_net_income": 60000, FILES: True}),
    ("neg+pos", 2026, {**P5, S: 30000, "jsa_contrib_reported": -500, "esa_contrib_reported": 300}),
    ("neg esa", 2026, {**P5, S: 30000, "esa_contrib_reported": -500}), ("neg ib", 2026, {**P5, S: 30000, "incapacity_benefit": -500}),
    ("carer neg jsa", 2026, {**P5, E: 8000, "care_hours": 40, "jsa_contrib_reported": -500}), ("carer", 2026, {**P5, E: 8000, "care_hours": 40}),
    ("neg pay", 2026, {**P5, E: -5000, S: 40000}), ("neg trade", 2026, {**P5, E: 40000, S: -5000}),
    ("giving files", 2026, {**P5, E: 30000, "payroll_giving": 1000, S: 10000}), ("giving", 2026, {**P5, E: 30000, "payroll_giving": 1000}),
    ("zero bal", 2026, {**P5, E: 40000, "student_loan_balance": 0}),
]


@pytest.mark.parametrize("region", ["LONDON", "SCOTLAND"])
def test_rows(region):
    out = []
    for name, y, p in ROWS:
        one = Simulation(situation={"people": {"a": {"age": {y: 38}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {y: region}}}})
        if FILES in p and FILES not in one.tax_benefit_system.variables:
            continue
        sim = Simulation(situation={"people": {"a": {"age": {y: 38}, **{k: {y: v} for k, v in p.items()}}}, "benunits": {"b": {"members": ["a"]}}, "households": {"h": {"members": ["a"], "region": {y: region}}}})
        v = [float(sim.calculate(n, y)[0]) for n in ("student_loan_repayment", "carers_allowance", "carer_support_payment", "plan_2_interest_rate", "marginal_tax_rate")]
        out.append(f"@{region[:3]} {name}: " + " ".join(f"{x:.4f}" if abs(x) < 1 else f"{x:.2f}" for x in v))
    pytest.fail("\n" + "\n".join(out), pytrace=False)
