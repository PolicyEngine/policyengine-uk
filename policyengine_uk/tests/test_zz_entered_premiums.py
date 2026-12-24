import pytest

from policyengine_uk import Simulation
from policyengine_uk.tests.test_housing_benefit_hospital_severe_disability_premium import (
    HOSPITAL_FLAGS,
    _working_age_situation,
)


def test_entered_premiums():
    y = 2025
    s = _working_age_situation(year=y)
    p1, p2 = s["people"].values()
    p1.pop("pip_dl_category")
    p1.update(self_employment_income={y: 1_560}, weekly_hours={y: 30})
    p2["private_pension_income"] = {y: 12_000}
    p2[HOSPITAL_FLAGS[1]] = {y: True}
    b = s["benunits"]["benunit"]
    b["housing_benefit_claimant_has_limited_capability_for_work"] = {y: False}
    b["claims_all_entitled_benefits"] = {y: False}
    b["benefits_premiums"] = {y: 3_205.80}
    s["households"]["household"]["rent"] = {y: 10_400}
    sim = Simulation(situation=s)
    assert float(sim.calculate("housing_benefit", y)[0]) == pytest.approx(
        9_234.94, abs=0.01
    )
