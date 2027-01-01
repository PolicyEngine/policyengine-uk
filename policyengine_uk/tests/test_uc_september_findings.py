"""Awards when the last qualifying young person leaves in September."""

import pytest

from policyengine_uk import Simulation


def family(year, region, pay, *, rent=0, student=False, credits=False):
    parent = {
        "age": {year: 40 if credits else 39},
        "employment_income": {year: pay},
    }
    child = {
        "age": {year: 16},
        "current_education": {year: "NOT_IN_EDUCATION"},
    }
    if student:
        parent["current_education"] = {year: "TERTIARY"}
        parent["is_in_full_time_education"] = {year: True}
    if credits:
        parent["child_tax_credit_reported"] = {year: 1}
        child["date_of_birth"] = {year: 20080406}
    members = ["parent", "child"]
    home = {
        "members": members,
        "region": {year: region},
        "council_tax": {year: 1500},
        "council_tax_band": {year: "D"},
    }
    if rent:
        home["rent"] = {year: rent}
        home["tenure_type"] = {year: "RENT_FROM_COUNCIL"}
    unit = {
        "members": members,
        "would_claim_uc": {year: not credits},
        "uc_has_deduction": {year: False},
        "would_claim_council_tax_reduction": {year: True},
    }
    return Simulation(
        situation={
            "people": {"parent": parent, "child": child},
            "benunits": {"family": unit},
            "households": {"home": home},
        }
    )


@pytest.mark.parametrize("pay, expected", [(27000, 574.8250), (30000, 79.8250)])
def test_student_loses_exception(pay, expected):
    # UC regs 12 and 14. Five times £776.78 less 55% of monthly net
    # earnings (£1,913.30 or £2,093.30) above £710. No later entitlement.
    sim = family(2026, "WALES", pay, student=True)
    assert sim.calculate("universal_credit", 2026)[0] == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("pay", [4900, 6000])
def test_scottish_tax_credits_keep_annual_assessment(pay):
    # Keep the annual premium with annual credits. The model then covers
    # the full bill even at £6,000 (a known overestimate of £120.63).
    sim = family(2024, "SCOTLAND", pay, credits=True)
    assert sim.calculate("child_tax_credit", 2024)[0] == pytest.approx(
        1623.5600, abs=0.001
    )
    assert sim.calculate("council_tax_reduction", 2024)[0] == pytest.approx(
        1500.0000, abs=0.001
    )


def test_northern_ireland_payment_ends_with_child():
    # SR 2025/60 regs 18 and 19. Five twelfths of £27,321.36 - £20,613.40.
    sim = family(2026, "NORTHERN_IRELAND", 0, rent=18000)
    payment = sim.calculate("northern_ireland_benefit_cap_payment", 2026)
    assert payment[0] == pytest.approx(2794.9833, abs=0.001)
