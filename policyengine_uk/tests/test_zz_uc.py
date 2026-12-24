"""Throwaway: print a couple whose limited capability moves."""

import pytest

from policyengine_uk import Simulation

WANTED = ["has_own_esa_award", "uc_limited_capability_for_WRA", "uc_LCWRA_element", "universal_credit_pre_benefit_cap", "universal_credit"]


@pytest.mark.parametrize("disabled", [0, 1])
@pytest.mark.parametrize("component", [0, 1])
def test_uc(component, disabled):
    people = {
        n: {
            "age": {2025: a},
            "is_claimant_or_partner": {2025: True},
            "is_benunit_head": {2025: i == 0},
            "weekly_hours": {2025: 20 * (i == 0)},
            "employment_income": {2025: 10_400 * (i == 0)},
            "is_disabled_for_benefits": {2025: i == disabled},
            "esa_includes_support_component": {2025: i == component},
        }
        for i, (n, a) in enumerate([("head", 45), ("partner", 42)])
    }
    m = list(people)
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {"b": {"members": m, "esa_income": {2025: 4_000}, "would_claim_uc": {2025: True}}},
            "households": {"h": {"members": m, "region": {2025: "NORTH_EAST"}}},
        }
    )
    raise AssertionError(f"c{component} d{disabled} " + " ".join(f"{v}={sim.calculate(v, 2025)}" for v in WANTED))
