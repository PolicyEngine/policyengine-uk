"""The higher earner of two partners does not depend on listing order.

Between equal incomes the High Income Child Benefit Charge falls on the partner
entitled to Child Benefit (ITEPA 2003 s. 681B), and the model takes the elder
where nobody reports it. The age used to be scaled down and added to a 32-bit
income, which lost it, so the order they were entered decided (#3339).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

COUPLE = {"is_claimant_or_partner": True, "is_parent": True}
CHILD = {"is_claimant_or_partner": False}


def in_every_order(people, variables, year=2026, region="NORTH_WEST", **options):
    """Each variable's results with ``people`` as entered, reversed, and with
    the children first: one household each, in one simulation. A person's
    variable gives a dictionary by name, and a family's the first family's
    number."""
    families = options.pop("families", {"family": list(people)})
    family = options.pop("family", {})
    names = list(people)
    orders = [names, names[::-1], names[2:] + names[1::-1]]
    situation = {"people": {}, "benunits": {}, "households": {}}
    for i, order in enumerate(orders):
        for name in order:
            situation["people"][f"{name} {i}"] = {
                key: {year: value} for key, value in people[name].items()
            }
        for unit, members in families.items():
            situation["benunits"][f"{unit} {i}"] = {
                "members": [f"{name} {i}" for name in order if name in members],
                **{key: {year: value} for key, value in family.items()},
            }
        situation["households"][f"home {i}"] = {
            "members": [f"{name} {i}" for name in order],
            "region": {year: region},
        }
    simulation = Simulation(situation=situation, **options)
    results = [{} for _ in orders]
    for variable in variables:
        entity = simulation.tax_benefit_system.variables[variable].entity.key
        values = np.asarray(simulation.calculate(variable, year)).reshape(3, -1)
        for order, row, result in zip(orders, values.tolist(), results):
            result[variable] = (
                dict(zip(order, row)) if entity == "person" else float(row[0])
            )
    return results


HIGHER = "is_higher_earner"
CHARGE = "CB_HITC"


def couple(first_income, second_income, first_age=42, second_age=38, **either):
    return {
        "first": {
            "age": first_age,
            **COUPLE,
            "employment_income_before_lsr": first_income,
            **either.get("first", {}),
        },
        "second": {
            "age": second_age,
            **COUPLE,
            "employment_income_before_lsr": second_income,
            **either.get("second", {}),
        },
        "child": {"age": 4, **CHILD, **either.get("child", {})},
    }


def higher(result):
    return [name for name, chosen in result[HIGHER].items() if chosen]


@pytest.mark.parametrize(
    "year, region, income, award, charge",
    [
        (2015, "SCOTLAND", 55_000, 1_076, 538),
        (2021, "WALES", 55_000, 1_099, 549),
        (2026, "NORTHERN_IRELAND", 70_000, 1_406, 703),
    ],
)
def test_the_partner_who_gets_child_benefit_is_charged_at_equal_incomes(
    year, region, income, award, charge
):
    # Neither income exceeds the other, so s. 681B(3) makes the younger, who
    # is entitled, liable, and s. 681B(4) does not reach the elder.
    people = couple(income, income, second={"child_benefit_reported": award})
    for result in in_every_order(people, [HIGHER, CHARGE], year, region):
        assert higher(result) == ["second"]
        assert result[CHARGE] == {"first": 0, "second": charge, "child": 0}


def test_a_higher_income_is_charged_whoever_gets_child_benefit():
    people = couple(70_001, 70_000, second={"child_benefit_reported": 1_406})
    for result in in_every_order(people, [HIGHER, CHARGE]):
        assert higher(result) == ["first"]
        assert result[CHARGE]["second"] == 0


def test_incomes_equal_to_the_penny_are_equal():
    # As 32-bit sums these are 60,200.371 and 60,200.367.
    people = couple(18_060.111, 60_200.37, first={"dividend_income": 42_140.259})
    for result in in_every_order(people, [HIGHER]):
        assert higher(result) == ["first"]


def test_the_elder_of_two_equal_earners_pays_where_nobody_reports_an_award():
    # Child Benefit of 27.05 a week is 1,406 a year in whole pounds. At
    # 70,000 the charge is (70,000 - 60,000) / 200 = 50% of it.
    for result in in_every_order(couple(70_000, 70_000), [HIGHER, CHARGE]):
        assert higher(result) == ["first"]
        assert result[CHARGE] == {"first": 703, "second": 0, "child": 0}


@pytest.mark.parametrize("income", [100, 12_570, 60_000, 80_000, 1_000_000])
def test_the_elder_comes_first_at_any_equal_income(income):
    for result in in_every_order(couple(income, income), [HIGHER]):
        assert higher(result) == ["first"]


@pytest.mark.parametrize("income", [0, -5_000])
def test_the_elder_comes_first_without_income(income):
    loss = {"self_employment_income": income}
    people = couple(0, 0, first=loss, second=loss)
    for result in in_every_order(people, [HIGHER]):
        assert higher(result) == ["first"]


def test_equal_income_of_different_kinds_is_still_equal():
    people = couple(70_000, 0, second={"dividend_income": 70_000})
    for result in in_every_order(people, [HIGHER, CHARGE], year=2018):
        assert higher(result) == ["first"]
        assert result[CHARGE]["second"] == 0


def test_one_pound_more_beats_age():
    for result in in_every_order(couple(70_000, 70_001), [HIGHER]):
        assert higher(result) == ["second"]


def test_the_head_comes_first_at_the_same_age():
    people = couple(
        70_000,
        70_000,
        first_age=40,
        second_age=40,
        first={"is_benunit_head": False},
        second={"is_benunit_head": True},
        child={"is_benunit_head": False},
    )
    for result in in_every_order(people, [HIGHER, CHARGE]):
        assert higher(result) == ["second"]
        assert result[CHARGE]["second"] == 703


@pytest.mark.parametrize(
    "year, region, charge",
    [
        # One child, at 55,000: (55,000 - 50,000) / 100 = 50% of Child Benefit
        # of 1,076 (20.70 x 52) or 1,248 (24.00 x 52) in whole pounds.
        (2015, "WALES", 538),
        (2019, "NORTHERN_IRELAND", 538),
        (2023, "SCOTLAND", 624),
    ],
)
def test_the_elder_pays_across_years_and_nations(year, region, charge):
    for result in in_every_order(couple(55_000, 55_000), [CHARGE], year, region):
        assert result[CHARGE] == {"first": charge, "second": 0, "child": 0}


def test_each_family_has_its_own_higher_earner():
    people = {
        **couple(70_000, 70_000),
        "tenant": {
            "age": 60,
            "is_claimant_or_partner": True,
            "employment_income_before_lsr": 70_000,
        },
    }
    families = {"family": ["first", "second", "child"], "tenants": ["tenant"]}
    for result in in_every_order(people, [HIGHER], families=families):
        assert sorted(higher(result)) == ["first", "tenant"]


def test_a_wider_taper_is_charged_to_the_elder():
    # (70,000 - 60,000) / (100,000 - 60,000) = 25% of 1,406.
    path = "gov.hmrc.income_tax.charges.CB_HITC.phase_out_end"
    reform = {path: {"2026": 100_000}}
    for result in in_every_order(couple(70_000, 70_000), [CHARGE], reform=reform):
        assert result[CHARGE] == {"first": 351, "second": 0, "child": 0}
