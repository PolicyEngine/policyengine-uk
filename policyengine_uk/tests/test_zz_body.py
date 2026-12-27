import pytest

from policyengine_uk.tests.test_contributory_esa_assessed_award import (
    COUNCIL_TENANT,
    IN_HOSPITAL,
    claimant,
    simulate,
    with_pension,
)


def test_body():
    L = []
    for uc in (True, False):
        for extra in ({}, {"housing_benefit_reported": 1}):
            sim = simulate(2025, [("SCOTLAND", [[with_pension(p, support=52, age=55, **extra, **{IN_HOSPITAL: True})]]) for p in (366, 367)], family_inputs={"would_claim_uc": uc}, home_inputs=COUNCIL_TENANT)
            L.append(f"hospital uc{uc} {extra} " + str([(v, [round(float(x), 2) for x in sim.calculate(v, 2025)]) for v in ("esa_contrib", "housing_benefit", "housing_benefit_hospital_disability_premium", "universal_credit")]))
    for region in ({}, {"council_tax": 1500}):
        sim = simulate(2019, [("WALES", [[claimant(work_related=52, age=a, esa_contrib_reported=r, esa_contrib_use_assessed_award=s)]]) for a, r, s in ((50, 4000, True), (50, 0, True), (50, 4000, False))], home_inputs={**COUNCIL_TENANT, **region})
        L.append("wales " + str([(v, [round(float(x), 2) for x in sim.calculate(v, 2019)]) for v in ("esa_contrib", "household_net_income")]))
    pytest.fail("\n".join(L), pytrace=False)
