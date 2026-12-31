"""Annual shares of the cap for families with a qualifying work history."""

import pytest
from policyengine_core.reforms import Reform

from policyengine_uk import Simulation


def family(region="NORTH_EAST", **inputs):
    return {
        "people": {"adult": {"age": {2026: 35}}, "child": {"age": {2026: 7}}},
        "benunits": {
            "family": {
                "members": ["adult", "child"],
                **{name: {2026: amount} for name, amount in inputs.items()},
            },
        },
        "households": {
            "home": {"members": ["adult", "child"], "region": {2026: region}}
        },
    }


def uc_family(months, region="NORTH_EAST", total=23_220):
    return family(
        region,
        universal_credit_pre_benefit_cap=20_000,
        housing_benefit_pre_benefit_cap=0,
        benefit_cap_welfare_benefits=total,
        uc_benefit_cap_grace_period_months=months,
    )


@pytest.mark.parametrize(
    "months,expected", [(0, 1200), (1, 1100), (8, 400), (9, 300), (10, 300), (12, 300)]
)
def test_uc_months(months, expected):
    # Reg. 82: £23,220 less £22,020 gives £100 per month outside grace.
    sim = Simulation(situation=uc_family(months))
    assert sim.calculate("benefit_cap_reduction", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


@pytest.mark.parametrize(
    "total,expected",
    [(22_019.99, 0), (22_020, 0), (22_020.01, 0.01), (22_020.04, 0.01)],
)
def test_penny_reduction(total, expected):
    # One penny over for a full year, or four pence over for three months.
    months = 9 if total == 22_020.04 else 0
    sim = Simulation(situation=uc_family(months, total=total))
    reduction = sim.calculate("benefit_cap_reduction", 2026)[0]
    assert (reduction > 0) == (expected > 0)
    assert reduction == pytest.approx(expected, abs=0.01)


@pytest.mark.parametrize(
    "weeks,expected", [(0, 5200), (1, 5100), (38, 1400), (39, 1300)]
)
def test_housing_benefit_recent_work(weeks, expected):
    # Reg. 75E: 39 weeks from the day after work ends leave 13 at £100.
    sim = Simulation(
        situation=family(
            universal_credit_pre_benefit_cap=0,
            would_claim_uc=False,
            would_claim_housing_benefit=True,
            working_tax_credit=0,
            housing_benefit_pre_benefit_cap=10_000,
            benefit_cap_welfare_benefits=27_220,
            housing_benefit_benefit_cap_grace_period_weeks=weeks,
        )
    )
    assert sim.calculate("benefit_cap_reduction", 2026)[0] == pytest.approx(
        expected, abs=0.01
    )


def test_northern_ireland_replaces_only_three_months():
    sim = Simulation(situation=uc_family(9, "NORTHERN_IRELAND"))
    payment = sim.calculate("northern_ireland_benefit_cap_payment", 2026)[0]
    assert payment == pytest.approx(300, abs=0.01)
    assert sim.calculate("universal_credit", 2026)[0] + payment == pytest.approx(
        20_000, abs=0.01
    )


def test_scottish_mitigation_uses_remaining_reduction():
    reform = Reform.from_dict(
        {
            "gov.contrib.scotland.benefit_cap_mitigation.in_effect": {"2026": True},
            "gov.contrib.scotland.benefit_cap_mitigation.take_up": {"2026": 0.75},
        },
        country_id="uk",
    )
    sim = Simulation(situation=uc_family(9, "SCOTLAND"), reform=reform)
    payment = sim.calculate("scottish_benefit_cap_mitigation", 2026)[0]
    assert payment == pytest.approx(225, abs=0.01)
