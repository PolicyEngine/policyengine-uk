import numpy as np
from test_uc_employment_expenses import situation
from policyengine_uk import Simulation

def test_show():
    out = []
    for married in (False, True):
        for interest in (0, 10_000):
            sim = Simulation(situation=situation({
                "r": {"age": 60, "employment_income": 20_000, "weekly_hours": 25, "employment_income_tax_paid": 1_486},
                "p": {"age": 60, "private_pension_income": 20_000, "savings_interest_income": interest},
            }, benunit={"would_claim_uc": False, "is_married": married}))
            out.append((married, interest, float(sim.calculate("income_support_applicable_income", 2024)[0]), sim.calculate("income_tax", 2024).tolist(), sim.calculate("legacy_means_test_deducted_income_tax", 2024).tolist()))
    assert False, out
