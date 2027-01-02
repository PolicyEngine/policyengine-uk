"""The spare bedroom and the weeks of a Universal Credit decision in Housing
Benefit: SI 2006/213 regs B13 and 71 and Sch 3 paras 13(9), 15(1)(a) and 24."""

import pytest

from policyengine_uk import Simulation

WORK = "uc_limited_capability_for_work"
ACTIVITY = "uc_limited_capability_for_WRA"


def award(
    adults, bedrooms=2, reverse=False, rent=7000, year=2024, name="housing_benefit"
):
    """Housing Benefit on a council rent in London, unless stated in 2024-25."""
    people = {
        f"adult{i}": {key: {year: value} for key, value in facts.items()}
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
        "rent": rent,
    }
    sim = Simulation(
        situation={
            "people": people,
            "benunits": {
                "family": {
                    "members": members,
                    **{key: {year: value} for key, value in family.items()},
                }
            },
            "households": {
                "home": {
                    "members": members,
                    **{key: {year: value} for key, value in home.items()},
                }
            },
        }
    )
    return sim.calculate(name, year)[0]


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
    # A past claim alone does not establish continuing credits (Sch 3 para 21).
    # Even where the allowance may be too low, B13 caps rent at £7,000 x 86%.
    facts = {ACTIVITY: True, "had_main_phase_esa_claim": True}
    assert award([tenant(7000, **facts)]) == pytest.approx(6020.0000, abs=0.001)


@pytest.mark.parametrize("other", [{}, {"pip_m": 0, "is_blind": True}])
def test_closed_claim_without_credits(other):
    facts = {
        ACTIVITY: True,
        "had_main_phase_esa_claim": True,
        "receives_limited_capability_for_work_credits": False,
        **other,
    }
    # No component without the credits (Sch 3 para 21(2)(b)):
    # £6,020 less 65% of (£7,000 - 52 x (£90.50 + £20.85)).
    assert award([tenant(7000, **facts)]) == pytest.approx(5233.6300, abs=0.001)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "bedrooms, rent, other, expected",
    [
        # 75% of the rent less 65% of £14,000 above 52 x (£142.25 + £29.75).
        (3, 10000, {}, 4213.6000),
        (3, 7000, {}, 1963.6000),
        (2, 10000, {}, 5313.6000),
        (3, 10000, {"pip_m": 0, "is_blind": True}, 4213.6000),
    ],
)
def test_credits_of_one_partner_and_decision_of_the_other(
    bedrooms, rent, other, expected, reverse
):
    # Sch 3 para 13(9): neither partner's claim brings the ordinary premium.
    never = {"had_main_phase_esa_claim": False}
    credited = {
        **tenant(7000, **never),
        WORK: False,
        "receives_limited_capability_for_work_credits": True,
        **other,
    }
    decided = {
        "age": 40,
        "private_pension_income": 7000,
        WORK: True,
        ACTIVITY: True,
        "receives_limited_capability_for_work_credits": False,
        **never,
    }
    adults = [credited, decided]
    assert award(
        adults, bedrooms=bedrooms, rent=rent, reverse=reverse
    ) == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "pay, expected",
    [
        # 86% of £5,200 less 65% of (£6,000 + £4,258.80) above
        # 52 x (£90.50 + £45.60 + £20.85). £20 a week of a carer's pay is left
        # out (Sch 4 para 5).
        (0, 3108.6900),
        (208, 3108.6900),
        (260, 3108.6900),
        (260.01, 3108.6900),
        (1040, 3108.6900),
        (1040.01, 3108.6835),
        (1300, 2939.6900),
    ],
)
def test_pay_of_a_carer_with_a_decision(pay, expected):
    carer = {
        "age": 45,
        "is_housing_benefit_claimant": True,
        "housing_benefit_reported": 4000,
        "private_pension_income": 6000,
        "carers_allowance": 4258.80,
        "employment_income": pay,
        "weekly_hours": pay / 832,
        "pip_m": 0,
        WORK: True,
        ACTIVITY: True,
        "had_main_phase_esa_claim": False,
        "receives_limited_capability_for_work_credits": False,
    }
    assert award([carer], rent=5200) == pytest.approx(expected, abs=0.001)


def esa(**facts):
    """A worked-out ESA award with a full year in the work-related group."""
    return {
        "age": 45,
        "esa_contrib_use_assessed_award": True,
        "esa_contrib_assessed_conditions_met": True,
        "esa_contrib_assessed_work_related_group_weeks": 52,
        **facts,
    }


CLAIMS = {"housing_benefit_reported": 5200, "is_housing_benefit_claimant": True}


@pytest.mark.parametrize("reverse", [False, True])
def test_claim_of_one_partner_and_decision_of_the_other(reverse):
    # The claimant has the award. Income £4,706 + £4,420 is below the applicable
    # amount, 52 x (£142.25 + £47.70) = £9,877.40, so 86% of the rent is due.
    adults = [esa(private_pension_income=4420, **CLAIMS), {"age": 44, ACTIVITY: True}]
    assert award(adults, rent=8000, reverse=reverse) == pytest.approx(
        6880.0000, abs=0.001
    )
    # The claimant has the decision, so the enhanced premium comes too:
    # 52 x (£142.25 + £47.70 + £29.75). Income £4,706 + £6,200.
    decided = {"age": 42, "private_pension_income": 6200, ACTIVITY: True, **CLAIMS}
    for name, expected in (
        ("housing_benefit_applicable_amount", 11424.4000),
        ("housing_benefit", 7000.0000),
    ):
        amount = award([decided, esa()], bedrooms=1, reverse=reverse, name=name)
        assert amount == pytest.approx(expected, abs=0.001)


@pytest.mark.parametrize(
    "decision, expected",
    [
        # Sch 3 para 22(2) in 2016: the named claimant keeps £29.05.
        (True, 7482.8000),
        # 52 x (£114.85 + £29.05).
        (False, 7482.8000),
    ],
)
def test_one_component_in_2016(decision, expected):
    adults = [esa(**CLAIMS), {"age": 44, ACTIVITY: decision}]
    amount = award(adults, year=2016, name="housing_benefit_applicable_amount")
    assert amount == pytest.approx(expected, abs=0.001)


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
