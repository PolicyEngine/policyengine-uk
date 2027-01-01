"""The spare bedroom and the weeks of a Universal Credit decision in Housing
Benefit: SI 2006/213 regs B13 and 71 and Sch 3 paras 13(9), 15(1)(a) and 24."""

import pytest

from policyengine_uk import Simulation

WORK = "uc_limited_capability_for_work"
ACTIVITY = "uc_limited_capability_for_WRA"


def award(adults, bedrooms=2, reverse=False):
    """Housing Benefit in 2024-25 on £7,000 of council rent in London."""
    people = {
        f"adult{i}": {key: {2024: value} for key, value in facts.items()}
        for i, facts in enumerate(adults)
    }
    if reverse:
        people = dict(reversed(people.items()))
    members = list(people)
    family = {
        "is_married": len(adults) == 2,
        "would_claim_uc": False,
        "would_claim_IS": False,
        "would_claim_housing_benefit": True,
    }
    home = {
        "region": "LONDON",
        "tenure_type": "RENT_FROM_COUNCIL",
        "num_bedrooms": bedrooms,
        "rent": 7000,
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": members,
                    **{key: {2024: value} for key, value in family.items()},
                }
            },
            "households": {
                "home": {
                    "members": members,
                    **{key: {2024: value} for key, value in home.items()},
                }
            },
        }
    )
    return sim.calculate("housing_benefit", 2024)[0]


def tenant(pension, **facts):
    return {
        "age": 45,
        "housing_benefit_reported": 5200,
        "private_pension_income": pension,
        "pip_m": 1492.40,
        WORK: True,
        **facts,
    }


@pytest.mark.parametrize(
    "pension, activity, expected",
    [
        # 86% of £7,000 less 65% of income above 52 x (£90.50 + £20.85).
        (5790.20, True, 6020.0000),
        (5790.21, True, 6019.9935),
        (7000, True, 5233.6300),
        # Without the decision on work-related activity: 52 x £90.50.
        (4706.00, False, 6020.0000),
        (4706.01, False, 6019.9935),
        (7000, False, 4528.9000),
    ],
)
def test_single_tenant_with_a_spare_bedroom(pension, activity, expected):
    assert award([tenant(pension, **{ACTIVITY: activity})]) == pytest.approx(
        expected, abs=0.001
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_couple_with_a_decision_each_and_a_spare_bedroom(reverse):
    partner = {"age": 40, ACTIVITY: True}
    # 86% of £7,000 less 65% of £11,000 above 52 x (£142.25 + £29.75).
    assert award([tenant(11000), partner], reverse=reverse) == pytest.approx(
        4683.6000, abs=0.001
    )


def test_past_claim_keeps_the_whole_rent():
    # The support component that a past claim can bring isn't counted yet. With
    # it the applicable amount is above the pension, so £6,020 is due.
    facts = {ACTIVITY: True, "had_main_phase_esa_claim": True}
    assert award([tenant(7000, **facts)]) > 6020


@pytest.mark.parametrize("reverse", [False, True])
def test_decision_starts_with_the_support_group(reverse):
    claimant = {
        "age": 42,
        "housing_benefit_reported": 5200,
        "is_housing_benefit_claimant": True,
        ACTIVITY: True,
        "esa_contrib_use_assessed_award": True,
        "esa_contrib_assessed_conditions_met": True,
        "esa_contrib_assessed_assessment_phase_weeks": 13,
        "esa_contrib_assessed_support_group_weeks": 39,
    }
    partner = {"age": 40, "private_pension_income": 9000}
    # Income: 52 x £90.50 + 39 x £47.70 + £9,000 = £15,566.30. Applicable amount:
    # 52 x £142.25 + 39 x (£47.70 + £29.75) = £10,417.55.
    assert award([claimant, partner], bedrooms=1, reverse=reverse) == pytest.approx(
        3653.3125, abs=0.001
    )
