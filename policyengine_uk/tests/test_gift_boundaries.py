"""Investment gift regressions at statutory income limits."""

import pytest

from policyengine_uk import Simulation


def family(year, people, region="LONDON", **inputs):
    members = list(people)
    return Simulation(
        situation={
            "people": {
                name: {k: {year: v} for k, v in data.items()}
                for name, data in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    **{k: {year: v} for k, v in inputs.items()},
                }
            },
            "households": {"home": {"members": members, "region": {year: region}}},
        }
    )


@pytest.mark.parametrize(
    "status, elder_gift, younger_age, roles, charge",
    [
        ("is_married", 0, 29, None, 1_406),
        ("is_married", 100, 29, None, 1_406),
        ("is_married", 0, 29, True, 1_406),
        ("is_couple", 0, 29, None, 1_406),
        (None, 0, 29, None, 1_406),
        (None, 0, 20, False, 0),
    ],
)
def test_charge_for_younger_adult(status, elder_gift, younger_age, roles, charge):
    people = {
        "older": dict(
            age=50, employment_income=20_000, charitable_investment_gifts=elder_gift
        ),
        "younger": dict(
            age=younger_age, employment_income=90_000, charitable_investment_gifts=1_000
        ),
        "child": dict(age=5),
    }
    if roles is not None:
        people["older"]["is_claimant_or_partner"] = True
        people["younger"]["is_claimant_or_partner"] = roles
        people["child"]["is_claimant_or_partner"] = False
    sim = family(
        2026,
        people,
        would_claim_child_benefit=True,
        **({status: True} if status else {}),
    )
    # ITEPA s.681B-C: a partner above £80,000 owes floor(52 × £27.05).
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, charge, 0], abs=0.01)


def test_unmarked_partner_ranking_after_gift_aid():
    sim = family(
        2026,
        {
            "older": dict(age=50, employment_income=95_000, gift_aid=8_000),
            "younger": dict(
                age=29, employment_income=90_000, charitable_investment_gifts=1_000
            ),
            "child": dict(age=5),
        },
        would_claim_child_benefit=True,
    )
    # £95,000 less £10,000 gross Gift Aid is below £89,000.
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, 1_406, 0], abs=0.01)


def test_supplied_higher_earner_breaks_tie():
    sim = family(
        2026,
        {
            "older": dict(
                age=50,
                employment_income=91_000,
                charitable_investment_gifts=1_000,
                is_higher_earner=False,
            ),
            "younger": dict(age=49, employment_income=90_000, is_higher_earner=True),
            "child": dict(age=5),
        },
        would_claim_child_benefit=True,
    )
    assert sim.calculate("CB_HITC", 2026) == pytest.approx([0, 1_406, 0], abs=0.01)


@pytest.mark.parametrize("gift", [140_000.04, 300_000.04, 600_000.04])
def test_large_gift_above_childcare_limit(gift):
    sim = family(
        2026,
        {
            "adult": dict(
                age=40,
                employment_income=100_000.01 + gift,
                charitable_investment_gifts=gift,
            )
        },
    )
    assert not sim.calculate("tax_free_childcare_meets_income_requirements", 2026)[0]
    assert not sim.calculate(
        "extended_childcare_entitlement_meets_income_requirements", 2026
    )[0]
