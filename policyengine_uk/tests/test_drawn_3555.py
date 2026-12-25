import pytest

from policyengine_uk import Simulation


@pytest.mark.parametrize("year, main, fixed", [(2015, 1934.4, 1861.6), (2017, 2358.2, 2303.6)])
def test_household(year, main, fixed):
    situation = {
        "people": {"p": {"age": {year: 70}, "private_pension_income": {year: 7_800}, "care_hours": {year: 40}, "would_claim_carers_allowance": {year: False}}},
        "benunits": {"b": {"members": ["p"], "would_claim_pc": {year: True}}},
        "households": {"h": {"members": ["p"]}},
    }
    now = Simulation(situation=situation)
    old = Simulation(situation=situation, reform={"gov.dwp.pension_credit.guarantee_credit.carer.addition": {str(year): 36}})
    out = [float(s.calculate(v, year)[0]) for s in (old, now) for v in ("guarantee_credit", "carer_minimum_guarantee_addition")]
    assert out == pytest.approx([main, 1872, fixed, fixed - main + 1872], abs=0.02)
