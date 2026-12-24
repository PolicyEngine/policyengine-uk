"""Throwaway look at renters on main's rules."""

import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("tenure", ["RENT_FROM_COUNCIL"])
@pytest.mark.parametrize("age,award", [(42, "uc_housing_costs_element"), (72, "housing_benefit")])
def test_two_renting_families(tenure, age, award):
    y = 2026
    uc = age < 70
    sim = Simulation(
        situation={
            "people": {n: {"age": {y: age}, "state_pension": {y: 0}, "is_household_head": {y: n == "a"}} for n in "ab"},
            "benunits": {
                f"f{n}": {
                    "members": [n],
                    "benunit_rent": {y: 5200},
                    "benunit_is_rent_liable": {y: True},
                    "would_claim_uc": {y: uc},
                    "would_claim_housing_benefit": {y: not uc},
                }
                for n in "ab"
            },
            "households": {"h": {"members": ["a", "b"], "region": {y: "LONDON"}, "tenure_type": {y: tenure}, "rent": {y: 5200}}},
        }
    )
    assert list(sim.calculate(award, y)) == [5200, 5200]
