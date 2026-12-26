import pytest
from policyengine_uk.tests.test_contributory_esa_assessed_award import (
    COUNCIL_TENANT, IN_HOSPITAL, simulate, with_pension,
)

NAMES = ("esa_contrib", "has_own_esa_award", "housing_benefit_hospital_disability_premium",
         "council_tax_reduction_working_age_adult_premiums", "housing_benefit")


@pytest.mark.parametrize("off", [False, True])
def test_rows(off):
    homes = []
    for pension, facts in ((366, {"support": 52}), (367, {"support": 52}), (367, {}), (366, {})):
        p = with_pension(pension, age=55, housing_benefit_reported=1, **{IN_HOSPITAL: True}, **facts)
        if off:
            p = {k: v for k, v in p.items() if not k.startswith("esa_contrib_assessed") and k != "esa_contrib_use_assessed_award"}
        homes.append(("SCOTLAND", [[p]]))
    s = simulate(2025, homes, family_inputs={"would_claim_uc": False}, home_inputs=COUNCIL_TENANT)
    assert False, "\n".join(f"@@ off={off} {n} {[round(float(x), 2) for x in s.calculate(n, 2025).tolist()]}" for n in NAMES)
