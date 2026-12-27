"""Throwaway: parts of Universal Credit for a mixed-age couple."""
import numpy as np
import pytest
from policyengine_uk import Simulation

N = ["universal_credit", "uc_maximum_amount", "uc_unearned_income", "uc_earned_income_before_work_allowance", "is_uc_eligible", "is_uc_entitled",
     "meets_pension_credit_age_conditions", "uc_income_reduction", "is_couple", "is_mixed_age_couple", "pension_credit", "council_tax_benefit",
     "council_tax_reduction_pensioner", "forgoes_universal_credit_for_tax_free_childcare", "uc_assessable_capital"]
P = ["is_uc_assessed_claimant", "is_uc_single_or_joint_claimant", "is_claimant_or_partner", "state_pension", "uc_individual_earned_income"]


def test_look():
    out = []
    for label, ages, tax, year in [("a", (40, 70), 1500, 2020), ("b", (40, 70), None, 2020), ("c", (60, 70), None, 2020), ("d", (60, 70), 1500, 2021), ("e", (61, 67), 1500, 2020)]:
        home = {"members": ["w", "o"], "region": {year: "WALES"}, "tenure_type": {year: "OWNED_OUTRIGHT"}}
        if tax:
            home["council_tax"] = {year: tax}
        sim = Simulation(situation={
            "people": {"w": {"age": {year: ages[0]}, "hours_worked": {year: 1820}, "self_employment_income": {year: 2000}}, "o": {"age": {year: ages[1]}}},
            "benunits": {"f": {"members": ["w", "o"], "would_claim_uc": {year: True}}}, "households": {"h": home}})
        out.append(label + " " + " ".join(f"{v}={np.asarray(sim.calculate(v, year)).tolist()}" for v in N + P))
    pytest.fail("\n".join("~~" + o[i:i + 380] for o in out for i in range(0, len(o), 380)), pytrace=False)
