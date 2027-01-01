"""Working-age Housing Benefit, SI 2006/213 reg B13 and Sch 3 paras 13–24."""

import pytest

from policyengine_uk.tests.test_hb_decision_and_spare_bedroom import (
    CLAIMS,
    award,
    esa,
    tenant,
)
from policyengine_uk.tests.test_hb_uc_assessment import ANSWER, NAMED, WRA, claims
from policyengine_uk.tests.test_housing_benefit_credited_couples import awards

pytestmark = pytest.mark.usefixtures("cloned_uk_tax_benefit_system")


@pytest.mark.parametrize("reverse", [False, True])
def test_children_and_partner_pay(reverse):
    def family(pension, pay):
        adults = [tenant(pension, **CLAIMS), {"age": 40, "employment_income": pay}]
        if reverse:
            adults.reverse()
        return adults + [{"age": 2}, {"age": 7}], {"is_married": True}

    result = claims(2024, family(11000, 0), family(0, 12000))
    # Until child allowances are included, retain 52 x (£142.25 + £60.60)
    # and disregard £20 a week from pay. Deduct 65% of the excess.
    assert result("housing_benefit") == pytest.approx([6706.3300, 6732.3300], abs=0.001)


def test_family_answer_is_local():
    pair = [{"age": 45, WRA: True}, {"age": 40}]
    eligible = {"housing_benefit_eligible": True}
    result = claims(
        2024, (pair, {**eligible, ANSWER: False}), (pair, eligible), together=True
    )
    # The second family can choose the extra £29.75 x 52.
    assert result("housing_benefit_applicable_amount") == pytest.approx(
        [7397.0000, 8944.0000], abs=0.001
    )


def test_family_answer_is_not_an_esa_claim():
    claimant = tenant(10000, **{NAMED: True, WRA: True, "pip_m": 0, "is_blind": True})
    # £6,020 less 65% of (£10,000 - 52 x (£142.25 + £29.75)).
    assert awards(2024, (claimant, {"age": 40}), rent=7000)[0] == pytest.approx(
        5333.6000, abs=0.001
    )


def test_credits_without_a_claim():
    facts = dict(
        uc_limited_capability_for_WRA=True,
        receives_limited_capability_for_work_credits=True,
        had_main_phase_esa_claim=False,
    )
    # £6,020 less 65% of (£7,000 - 52 x (£90.50 + £20.85)).
    assert award([tenant(7000, **facts)]) == pytest.approx(5233.6300, abs=0.001)


def test_continuing_claim():
    claimant = tenant(10000, **CLAIMS, had_main_phase_esa_claim=True, **{WRA: True})
    credited = dict(claimant, receives_limited_capability_for_work_credits=True)
    partner = {"age": 40}
    # £133.30 + £27.90, plus £44.70 only with credits on the same claim.
    for person, expected in [(credited, 6020.0000), (claimant, 4968.5600)]:
        assert award([person, partner], year=2023) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_claim_decision_and_credits_of_either_partner(reverse):
    past = "had_main_phase_esa_claim"
    credits = "receives_limited_capability_for_work_credits"
    named = dict(CLAIMS, age=45, is_blind=True, is_disabled_for_benefits=True)
    named.update({"private_pension_income": 11_500, WRA: True})
    partner = {"age": 40, "uc_limited_capability_for_work": True}
    pairs = [
        (named, {**partner, past: True, credits: True}),
        ({**named, past: True}, {**partner, credits: True}),
        (named, {**partner, past: True, credits: False}),
        (named, {**partner, past: False, credits: True}),
    ]
    result = claims(2024, *((pair[::-1] if reverse else pair, {}) for pair in pairs))
    # Sch 3 para 21(1) and (2) ask for the claim, the decision and the credits
    # of "the claimant or the claimant's partner". £7,000 less 65% of £11,500
    # above 52 x (£142.25 + £29.75 + £47.70), or without the last one.
    assert result("housing_benefit") == pytest.approx(
        [6950.8600, 6950.8600, 5338.6000, 5338.6000], abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_reduced_rent_once_the_component_counts(reverse):
    past = "had_main_phase_esa_claim"
    credits = "receives_limited_capability_for_work_credits"
    both = {past: True, credits: True}
    # £10,000 x 75% less 65% of £12,000 above 52 x (£90.50 + £20.85 + £47.70).
    single = tenant(12_000, **{WRA: True}, **both)
    assert award([single], bedrooms=3, rent=10_000) == pytest.approx(
        5075.8900, abs=0.001
    )
    # The claim is one partner's and the credits are the other's. £7,000 x 75%
    # less 65% of £12,000 above 52 x (£142.25 + £47.70).
    claimant = tenant(12_000, **CLAIMS, **{past: True, credits: False})
    partner = {"age": 40, WRA: True, past: False, credits: True}
    assert award([claimant, partner], bedrooms=3, reverse=reverse) == pytest.approx(
        3870.3100, abs=0.001
    )
    # The claimant has the decision on work-related activity: £29.75 more.
    claimant = {**claimant, WRA: True}
    partner = {**partner, WRA: False, "uc_limited_capability_for_work": True}
    assert award(
        [claimant, partner], bedrooms=3, rent=10_000, reverse=reverse
    ) == pytest.approx(7125.8600, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("year", [2015, 2016])
def test_claimants_own_component_beside_credits(year, reverse):
    both = {
        "had_main_phase_esa_claim": True,
        "receives_limited_capability_for_work_credits": True,
        "uc_limited_capability_for_work": True,
    }
    claimant = {"age": 45, "private_pension_income": 9_500, **CLAIMS, **both}
    pair = [claimant, {"age": 40, WRA: True, **both}]
    result = claims(
        year,
        (pair[::-1] if reverse else pair, {"housing_benefit_has_main_phase_esa": True}),
    )
    # Para 22(2): £29.05, not the partner's £36.20.
    # £7,000 less 65% of £9,500 above 52 x (£114.85 + £29.05).
    assert result("housing_benefit") == pytest.approx([5688.8200], abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
def test_partners_component(reverse):
    partner = esa(
        esa_contrib_assessed_work_related_group_weeks=0,
        esa_contrib_assessed_assessment_phase_weeks=13,
        esa_contrib_assessed_support_group_weeks=39,
        **{WRA: True},
    )
    # Support cancels for 39 weeks. £6,880 - 65% x 52 x (2 x £95.55 - £150.15).
    assert award(
        [esa(**CLAIMS), partner], rent=8000, year=2026, reverse=reverse
    ) == pytest.approx(5495.8900, abs=0.001)
    # Para 22(2) in 2015: £6,880 - 65% x (£4,420 + 52 x (£73.10 - £114.85)).
    assert award(
        [esa(private_pension_income=4420, **CLAIMS), {"age": 40, WRA: True}],
        rent=8000,
        year=2015,
        reverse=reverse,
    ) == pytest.approx(5418.1500, abs=0.001)


@pytest.mark.parametrize(
    "income, expected",
    [(11948.19, 5590.0000), (11948.20, 5590.0000), (11948.21, 5589.9935)],
)
def test_spare_room_cap(income, expected):
    # 65% of £1,400 above £10,548.20 equals 14% of £6,500.
    adults = [tenant(income, **CLAIMS), {"age": 40}, {"age": 7}, {"age": 2}]
    assert award(adults, bedrooms=3, rent=6500) == pytest.approx(expected, abs=0.001)
