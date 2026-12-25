import numpy as np
from policyengine_uk import Simulation
def run(student, partner=None, child=None, y=2026):
    who = {"s": {"age": 40, "is_parent": True, "current_education": "TERTIARY", "childcare_grant_full_time_student": True, **student}}
    if partner: who["p"] = {"age": 40, **partner}
    who["c"] = {"age": 5, "childcare_expenses": 12_000, **(child or {})}
    s = Simulation(situation={"people": {k: {a: {y: b} for a, b in v.items()} for k, v in who.items()}, "benunits": {"b": {"members": list(who)}}, "households": {"h": {"members": list(who), "region": {y: "LONDON"}}}})
    main = s.calculate("maintenance_loan_household_income", y)[0]
    return [round(float(s.calculate(v, y)[0]), 2) for v in ("adult_dependants_grant", "childcare_grant", "parents_learning_allowance", "student_support_contribution", "student_support_dependants_income")] + [("main income", round(float(main), 2))]
def test_show():
    out = {
        "50k dividends": run({"dividend_income": 50_000}),
        "50k assessed 0": run({"dividend_income": 50_000, "childcare_grant_assessed_dependants_income": 0}),
        "100k assessed 0": run({"dividend_income": 100_000, "childcare_grant_assessed_dependants_income": 0}, child={"childcare_expenses": 15_000}),
        "partner 12746": run({}, {"employment_income": 12_746}, {"age": 3}),
        "loss": run({}, {"self_employment_income": 15_000, "loss_relief": 3_000}),
    }
    assert False, "SHOW " + repr(out)
