"""Payee selection for synthetic legacy claims for couples."""

import pytest

from policyengine_uk import Simulation

ESA = "is_on_income_related_esa"
JSA = "is_on_income_based_jsa"
HB = "is_housing_benefit_benefit_cap_exempt_specified_benefit"


def family(
    head, partner=None, reverse=False, *, year=2025, region="NORTH_EAST", **awards
):
    people = {"head": {"age": 45, **head}}
    if partner is not None:
        people["partner"] = {"age": 42, **partner}
    if reverse:
        people = dict(reversed(people.items()))
    members = list(people)
    simulation = Simulation(
        situation={
            "people": {
                name: {key: {year: value} for key, value in inputs.items()}
                for name, inputs in people.items()
            },
            "benunits": {
                "family": {
                    "members": members,
                    "would_claim_uc": {year: False},
                    **{key: {year: value} for key, value in awards.items()},
                }
            },
            "households": {"home": {"members": members, "region": {year: region}}},
        }
    )
    return simulation


@pytest.mark.parametrize("reverse", [False, True])
def test_working_member_is_not_payee(reverse):
    # £200/week at 20 hours exceeds permitted work but is below 24 hours.
    sim = family(
        dict(
            weekly_hours=20,
            employment_income=10_400,
            esa_income_reported=4_000,
            esa_includes_support_component=True,
        ),
        dict(esa_income_reported=1_200, esa_includes_support_component=False),
        reverse,
        housing_benefit_pre_benefit_cap=20_000,
        would_claim_housing_benefit=True,
    )
    assert sim.calculate("esa_income", 2025).tolist() == [5_200]
    assert (sim.calculate(ESA, 2025).tolist(), sim.calculate(HB, 2025).tolist()) == (
        [reverse, not reverse],
        [False],
    )
    # HB Regs 75CA(2)(d): £25,200 less the £22,020 limit outside London.
    assert sim.calculate("housing_benefit", 2025).tolist() == [16_820]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("award,status", [("jsa_income", JSA), ("esa_income", ESA)])
@pytest.mark.parametrize(
    "hours,head_paid", [(0, True), (15.9, True), (16, False), (24, True)]
)
def test_entered_award(reverse, award, status, hours, head_paid):
    # £100/week is within the higher ESA limit. At 24 hours neither
    # member can claim, so the entered award keeps its original payee.
    sim = family(
        dict(weekly_hours=hours, employment_income=5_200 if hours else 0),
        {},
        reverse,
        **{award: 3_000},
    )
    assert sim.calculate(award, 2025).tolist() == [3_000]
    assert sim.calculate(status, 2025).tolist() == [
        head_paid != reverse,
        head_paid == reverse,
    ]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "year,region,ages,pay,housing",
    [
        (2025, "NORTH_EAST", (45, 42), 10_400, 20_000),
        (2025, "SCOTLAND", (45, 42), 10_400, 20_000),
        (2025, "NORTHERN_IRELAND", (45, 42), 10_400, 20_000),
        (2025, "LONDON", (45, 42), 10_400, 24_000),
        (2019, "NORTH_EAST", (45, 42), 9_000, 20_000),
        (2025, "NORTH_EAST", (68, 55), 0, 20_000),
    ],
)
def test_entered_esa_keeps_support_component(reverse, year, region, ages, pay, housing):
    sim = family(
        dict(age=ages[0], weekly_hours=20 if pay else 0, employment_income=pay),
        dict(age=ages[1]),
        reverse,
        year=year,
        region=region,
        esa_income=5_200,
        housing_benefit_pre_benefit_cap=housing,
        would_claim_housing_benefit=True,
    )
    # HB Regs 75F(1)(a): the inferred support component exempts the couple.
    assert sim.calculate("housing_benefit", year).tolist() == [housing]
    for variable in (ESA, "has_own_esa_award", "esa_includes_support_component"):
        assert sim.calculate(variable, year).tolist() == [reverse, not reverse]
    assert sim.calculate(HB, year).tolist() == [True]


@pytest.mark.parametrize("reverse", [False, True])
def test_entered_esa_stays_with_the_elder_beside_a_contributory_award(reverse):
    # Either member could hold it, so the usual choice stands.
    sim = family({}, dict(esa_contrib=2_600), reverse, esa_income=3_000)
    assert sim.calculate("esa_income", 2025).tolist() == [3_000]
    assert sim.calculate(ESA, 2025).tolist() == [not reverse, reverse]


@pytest.mark.parametrize("award,status", [("jsa_income", JSA), ("esa_income", ESA)])
def test_single_person(award, status):
    sim = family({}, **{award: 3_000})
    assert sim.calculate(status, 2025).tolist() == [True]
