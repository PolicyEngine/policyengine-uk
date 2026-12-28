"""Prints the deduction for every way of entering another adult's course, then stops on purpose."""
import itertools
from policyengine_uk import Simulation

Y = 2026


def home(cost, other, owner=None, **unit):
    return Simulation(
        situation={
            "people": {
                "o": {k: {Y: v} for k, v in {"age": 70, "state_pension": 10_400, "is_household_head": True}.items()},
                "a": {k: {Y: v} for k, v in other.items()},
            },
            "benunits": {
                "x": {"members": ["o"], **{k: {Y: v} for k, v in {"claims_all_entitled_benefits": True, "pension_credit_eligible_housing_costs": cost * 52, **unit}.items()}},
                "y": {"members": ["a"], "claims_all_entitled_benefits": {Y: False}, "would_claim_uc": {Y: False}},
            },
            "households": {"h": {"members": ["o", "a"], "tenure_type": {Y: (owner or {}).get("tenure", "OWNED_OUTRIGHT")}, "region": {Y: "LONDON"}}},
        }
    )


def test_zz():
    out = []
    levels = [None, "NOT_IN_EDUCATION", "UPPER_SECONDARY", "POST_SECONDARY", "TERTIARY"]
    for age, level, full, he in itertools.product([17, 18, 19, 24, 40], levels, [None, True, False], [None, True]):
        other = {"age": age, "weekly_hours": 20, "employment_income": 15_600}
        for k, v in (("current_education", level), ("is_in_full_time_education", full), ("in_HE", he)):
            if v is not None:
                other[k] = v
        w = home(150, other).calculate("pension_credit", Y)[0] / 52
        out.append(f"ZZ {age} {level} full={full} he={he}: {w:.2f}")
    for cost, debt in ((150, 100_000), (0, 100_000), (150, 0)):
        s = home(cost, {"age": 25, "current_education": "NOT_IN_EDUCATION"}, {"tenure": "OWNED_WITH_MORTGAGE"}, support_for_mortgage_interest_loan_capital=debt)
        f = lambda v: s.calculate(v, Y)[0] / 52
        out.append(f"ZZ smi cost={cost} debt={debt}: PC {f('pension_credit'):.2f} loan {f('support_for_mortgage_interest_loan'):.2f} loan deduction {f('support_for_mortgage_interest_non_dependant_deductions'):.2f} addition {f('housing_costs_minimum_guarantee_addition'):.2f}")
    assert False, "\n" + "\n".join(out)
