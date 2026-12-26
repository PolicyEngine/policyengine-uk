"""Throwaway: Housing Benefit in two homes."""
import pytest
from policyengine_uk.tests.test_pension_credit_housing_costs_by_clause import (
    BOARD, RELATIVE, claimant, deductions_and_awards, family, simulate)

RENT = 200 * 52


@pytest.mark.parametrize("part", range(2))
def test_look(part):
    out = []
    son = {"age": 41, "weekly_hours": 37, "employment_income": 700 * 52, **RELATIVE}
    pair = lambda a, b: family({"age": 41, "weekly_hours": 37, "employment_income": a}, {"age": 41, "weekly_hours": 8, "employment_income": b}, would_claim_uc=False)
    homes = [
        ("son personal", son | {"personal_rent": BOARD}, None),
        ("son boarder", son | {"rent_paid_as_boarder": BOARD, "personal_rent": BOARD}, None),
        ("son nothing", son, None),
    ] if part == 0 else [("on 266", None, pair(10692.76, 3139.24)), ("above 266", None, pair(10693, 3139.24))]
    for label, person, two in homes:
        for cost in (30, 150):
            owner = claimant(cost, person={"personal_rent": RENT})
            other = two or family(person)
            sim = simulate([owner, other], 2025, rent=RENT, tenure_type="RENT_FROM_HA")
            d, a = deductions_and_awards(sim, 2025)
            hb = sim.calculate("housing_benefit_non_dep_deductions", 2025)[0] / 52
            out.append(f"LOOK {label} {cost}: pc deduction {d[0]:.2f} hb deduction {hb:.2f} hb {sim.calculate('housing_benefit', 2025)[0] / 52:.2f}")
    raise AssertionError("\n".join(out))
