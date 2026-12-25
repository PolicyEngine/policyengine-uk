"""Throwaway check of Healthy Start; not for merging."""

import numpy as np
import pytest

from policyengine_uk import Simulation

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("location,sister_flag,want", [("IN_BENEFIT_UNIT", True, 221), ("ELSEWHERE", True, 0), ("IN_BENEFIT_UNIT", False, 0), ("UNKNOWN", True, 0)])
def test_mother_without_a_benefit_beside_a_covered_sister(location, sister_flag, want):
    y = 2024
    m = ["parent", "mother", "sister", "baby"]
    s = {"people": {
        "parent": {"age": {y: 50}, "is_claimant_or_partner": {y: True}},
        "mother": {"age": {y: 23}, "is_claimant_or_partner": {y: False}, "is_parent": {y: True}, "current_education": {y: "NOT_IN_EDUCATION"}},
        "sister": {"age": {y: 17}, "is_claimant_or_partner": {y: False}, "is_parent": {y: sister_flag}, "current_education": {y: "UPPER_SECONDARY"}},
        "baby": {"age": {y: 0}, "date_of_birth": {y: 20240406}, "is_looked_after_by_local_authority": {y: True}, "healthy_start_mother_location": {y: location}}},
        "benunits": {"u": {"members": m, "universal_credit": {y: 0}, "income_support": {y: 1000}, "child_tax_credit": {y: 0}, "working_tax_credit": {y: 0}}},
        "households": {"h": {"members": m, "region": {y: "LONDON"}}}}
    got = np.asarray(Simulation(situation=s).calculate("healthy_start_vouchers", y))
    np.testing.assert_allclose(got, [0, 0, 0, want], atol=0.01)
