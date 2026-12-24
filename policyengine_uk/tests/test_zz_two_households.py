import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_housing_benefit_hospital_severe_disability_premium import (
    HOSPITAL_FLAGS,
    _working_age_situation,
)


@pytest.mark.parametrize("second", [False, True])
def test_two_households(second):
    y = 2025
    s = _working_age_situation(year=y)
    p1, p2 = s["people"].values()
    p1.pop("pip_dl_category")
    p1.update(employment_income={y: 12_000}, weekly_hours={y: 15})
    p2["private_pension_income"] = {y: 6_000}
    p2[HOSPITAL_FLAGS[1]] = {y: True}
    b = s["benunits"]["benunit"]
    b.pop("housing_benefit_claimant_has_limited_capability_for_work")
    b["housing_benefit_has_main_phase_esa"] = {y: True}
    b["claims_all_entitled_benefits"] = {y: False}
    s["households"]["household"]["rent"] = {y: 10_400}
    if second:
        s["people"]["other"] = {"age": {y: 40}}
        s["benunits"]["other_unit"] = {
            "members": ["other"],
            "housing_benefit_claimant_has_limited_capability_for_work": {y: True},
        }
        s["households"]["other_home"] = {
            "members": ["other"],
            "country": {y: "ENGLAND"},
            "region": {y: "NORTH_WEST"},
        }
    sim = Simulation(situation=s)

    def value(v):
        return float(np.asarray(sim.calculate(v, y))[0])

    got = {
        v: value(v)
        for v in (
            "housing_benefit_claimant_has_limited_capability_for_work",
            "housing_benefit_hospital_disability_premium",
            "housing_benefit_applicable_amount",
            "housing_benefit",
        )
    }
    print(got)
    assert got["housing_benefit"] == pytest.approx(3_927.17, abs=0.01), got
