"""Three choices between equals do not depend on listing order (#3339).

Which disabled partner a carer looks after, who gets a couple's winter fuel
payment, and whose marginal capital gains tax rate is calculated went to whoever
was entered first, even where age or being the head of the family tells the
people apart.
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


CARED_FOR = "is_cared_for_by_carer_benefit_recipient"
GAINS_RANK = "adult_index_cg"


def chosen(result, variable):
    return sorted(name for name, value in result[variable].items() if value)


def disabled_couple(first_age, second_age, **first):
    disabled = {
        "is_claimant_or_partner": True,
        "is_severely_disabled_for_carers_allowance": True,
    }
    return {
        "first": {"age": first_age, **disabled, **first},
        "second": {"age": second_age, **disabled},
        "carer": {
            "age": 30,
            "is_claimant_or_partner": True,
            "receives_carer_benefit": True,
        },
    }


FAMILIES = {"couple": ["first", "second"], "carers": ["carer"]}


@pytest.mark.parametrize(
    "year, region",
    [
        (2015, "WALES"),
        (2019, "LONDON"),
        (2024, "NORTHERN_IRELAND"),
        (2026, "SCOTLAND"),
    ],
)
def test_one_carer_looks_after_the_elder_partner(year, region):
    people = disabled_couple(60, 55)
    for result in in_every_order(people, [CARED_FOR], year, region, families=FAMILIES):
        assert chosen(result, CARED_FOR) == ["first"]


def test_a_partner_who_is_not_a_carer_still_comes_first():
    # The elder is a carer too, and looks after the younger.
    people = disabled_couple(60, 55, receives_carer_benefit=True)
    people["carer"]["receives_carer_benefit"] = False
    for result in in_every_order(people, [CARED_FOR], families=FAMILIES):
        assert chosen(result, CARED_FOR) == ["second"]


def test_the_head_is_cared_for_when_partners_are_the_same_age():
    people = disabled_couple(60, 60, is_benunit_head=False)
    people["second"]["is_benunit_head"] = True
    people["carer"]["is_benunit_head"] = True
    for result in in_every_order(people, [CARED_FOR], families=FAMILIES):
        assert chosen(result, CARED_FOR) == ["second"]


def test_the_household_heads_family_takes_a_carer_first():
    people = disabled_couple(60, 60)
    for name in people:
        people[name]["is_household_head"] = name == "second"
    apart = {"one": ["first"], "two": ["second"], "carers": ["carer"]}
    for result in in_every_order(people, [CARED_FOR], families=apart):
        assert chosen(result, CARED_FOR) == ["second"]


def pensioners(first_age, second_age):
    reports = {"is_claimant_or_partner": True, "pension_credit_reported": 500}
    return {
        "first": {"age": first_age, **reports, "is_benunit_head": False},
        "second": {"age": second_age, **reports, "is_benunit_head": True},
    }


@pytest.mark.parametrize(
    "region, payment",
    [
        ("WALES", "winter_fuel_payment"),
        ("NORTHERN_IRELAND", "winter_fuel_payment"),
        ("SCOTLAND", "pension_age_winter_heating_payment"),
    ],
)
def test_the_head_gets_the_payment_where_both_partners_report_the_benefit(
    region, payment
):
    for result in in_every_order(pensioners(73, 73), [payment], region=region):
        assert chosen(result, payment) == ["second"]
    if payment == "winter_fuel_payment":
        # One payment of £200 for a couple on Pension Credit, both under 80.
        assert result[payment]["second"] == 200


def test_the_elder_still_gets_it_before_the_head():
    payment = "winter_fuel_payment"
    for result in in_every_order(pensioners(74, 73), [payment]):
        assert result[payment] == {"first": 200, "second": 0}


@pytest.mark.parametrize("gains", [0, 5_000, -5_000])
def test_equal_gains_rank_by_age(gains):
    people = {
        "first": {"age": 38, "capital_gains_before_response": gains},
        "second": {"age": 42, "capital_gains_before_response": gains},
        "child": {"age": 17, "capital_gains_before_response": 9_000},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        assert result[GAINS_RANK] == {"first": 2, "second": 1, "child": 0}


def test_larger_gains_still_come_first():
    people = {
        "first": {"age": 38, "capital_gains_before_response": 5_001},
        "second": {"age": 42, "capital_gains_before_response": 5_000},
        "third": {"age": 70},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        assert result[GAINS_RANK] == {"first": 1, "second": 2, "third": 3}


def test_equal_gains_at_the_same_age_put_the_household_head_first():
    people = {
        "first": {"age": 40, "is_household_head": False},
        "second": {"age": 40, "is_household_head": True},
    }
    for result in in_every_order(people, [GAINS_RANK]):
        assert result[GAINS_RANK] == {"first": 2, "second": 1}


def test_a_reform_does_not_bring_back_the_order():
    reform = {"gov.dwp.carers_allowance.rate": {"2026": 0}}
    people = disabled_couple(60, 55)
    for result in in_every_order(people, [CARED_FOR], families=FAMILIES, reform=reform):
        assert chosen(result, CARED_FOR) == ["first"]
