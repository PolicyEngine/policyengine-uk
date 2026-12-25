import numpy as np
from policyengine_uk import Simulation

STUDENT = dict(age=40, is_parent=True, current_education="TERTIARY", maintenance_loan_in_higher_education=True, childcare_grant_full_time_student=True)
CHILD = dict(age=5, childcare_expenses=15000)
TEEN = dict(age=17, current_education="UPPER_SECONDARY")
CASES = {
    "teen 15000": [STUDENT, CHILD, {**TEEN, "employment_income": 15000}],
    "teen 15000 esa 2000": [STUDENT, CHILD, {**TEEN, "employment_income": 15000, "esa_contrib_reported": 2000}],
    "maintenance 15000": [{**STUDENT, "maintenance_income": 15000}, CHILD],
    "maintenance 15000 lump 900": [{**STUDENT, "maintenance_income": 15000}, {**CHILD, "lump_sum_income": 900}],
    "maintenance 15000 profit 900": [{**STUDENT, "maintenance_income": 15000}, {**CHILD, "self_employment_income": 900, "self_employment_gross_receipts": 900}],
    "maintenance 15000 isa 900": [{**STUDENT, "maintenance_income": 15000}, {**CHILD, "tax_free_savings_income": 900}],
    "spouse profit 15000 loss bf 3000": [STUDENT, dict(age=40, is_parent=True, self_employment_income=15000, loss_relief=3000), CHILD],
    "spouse 15000": [STUDENT, dict(age=40, is_parent=True, employment_income=15000), CHILD],
    "teen 12000 class 3 500": [STUDENT, CHILD, {**TEEN, "age": 19, "employment_income": 12000, "ni_class_3": 500}],
    "teen 12000 trading loss 700": [STUDENT, CHILD, {**TEEN, "employment_income": 12000, "trading_loss": 700}],
    "teen 12000 maintenance paid 1000": [STUDENT, CHILD, {**TEEN, "employment_income": 12000, "maintenance_expenses": 1000}],
    "teen 12000 ssp 1000 entered ni": [STUDENT, CHILD, {**TEEN, "employment_income": 12000, "statutory_sick_pay": 1000, "national_insurance": 34.40}],
    "own div 50000 lone": [{**STUDENT, "dividend_income": 50000}, {**CHILD, "childcare_expenses": 12000}],
}


def test_values():
    out = []
    for name, people in CASES.items():
        ids = [f"p{i}" for i in range(len(people))]
        sim = Simulation(situation=dict(
            people={n: {k: {2026: v} for k, v in p.items()} for n, p in zip(ids, people)},
            benunits=dict(b=dict(members=ids)),
            households=dict(h=dict(members=ids, country={2026: "ENGLAND"})),
        ))
        out.append(name + ": " + " | ".join(f"{float(sim.calculate(v, 2026)[0]):.2f}" for v in ["student_support_dependants_income", "childcare_grant", "parents_learning_allowance", "adult_dependants_grant"]))
    raise AssertionError("\n" + "\n".join(out))
