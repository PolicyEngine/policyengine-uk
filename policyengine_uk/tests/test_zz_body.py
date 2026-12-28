"""Figures of the description that no test of the change asks for."""
import pytest

from policyengine_uk.tests.test_contributory_esa_assessed_award import claimant, simulate, tax_credit_families, PREVIOUS

HOME = {"council_tax": 1_500, "savings": 0}


def test_merton_and_scotland():
    s = simulate(2025, [("ENGLAND", [[claimant(39, assessment=13, pension=105, private_pension_income=5_460)]])], family_inputs={"would_claim_uc": False, "would_claim_council_tax_reduction": True}, home_inputs={**HOME, "region": "LONDON", "local_authority": "MERTON"})
    a = s.calculate("council_tax_reduction", 2025).tolist()
    s = simulate(2025, [("SCOTLAND", [[claimant(work_related=52, age=29, pension=60, private_pension_income=3_120)]])], family_inputs={"would_claim_uc": True, "would_claim_council_tax_reduction": True}, home_inputs=HOME)
    b = s.calculate("council_tax_reduction", 2025).tolist()
    assert (a, b) == (pytest.approx([858.58], abs=0.01), pytest.approx([876.00], abs=0.01))


@pytest.mark.parametrize("year", [2018, 2024])
def test_targeted_childcare(year):
    """Pay of £12,000 and an award: with and without last year's income, and by the switch."""
    out = []
    for switch in (True, False):
        s = tax_credit_families(year, {}, {PREVIOUS: 12_000}, {PREVIOUS: 16_190}, pay=12_000, work_related=0, support=52, esa_contrib_use_assessed_award=switch)
        out.append((s.calculate("tax_credits_relevant_income", year).tolist(), s.calculate("meets_working_tax_credit_criteria_for_targeted_childcare_entitlement", year).tolist(), s.calculate("working_tax_credit", year).tolist()))
    assert [x[1] for x in out] == [[True, year == 2018, year == 2018], [True, True, True]], out
