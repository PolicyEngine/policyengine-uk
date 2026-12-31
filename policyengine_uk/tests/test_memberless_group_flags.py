"""A true-or-false input on a family or household given without members
reaches the people's own family or household.

policyengine-core puts each person in a group of their own when the situation
lists no members, and the group's inputs should follow them there.
policyengine-core 3.49.19 to 3.49.21 drop the true-or-false ones and raise
nothing, so a family entered as not claiming Universal Credit was awarded it.
3.49.22 keeps them (PolicyEngine/policyengine-core#829).
"""

import pytest

from policyengine_core.errors import SituationParsingError

from policyengine_uk import Simulation

YEAR = 2025
ADULT = {"adult": {"age": {YEAR: 30}}}


def adults_value(situation: dict, variable: str):
    simulation = Simulation(situation={"people": ADULT, **situation})
    (value,) = simulation.calculate(variable, YEAR, map_to="person").tolist()
    return value


def test_the_adult_gets_universal_credit_by_default():
    assert adults_value({}, "would_claim_uc")
    assert adults_value({}, "universal_credit") > 0


@pytest.mark.parametrize("key", ["benunit", "benunits"])
def test_a_family_flag_reaches_the_adult(key):
    family = {"would_claim_uc": {YEAR: False}}
    situation = {key: family if key == "benunit" else {"family": family}}
    assert not adults_value(situation, "would_claim_uc")
    assert adults_value(situation, "universal_credit") == 0


@pytest.mark.parametrize("key", ["benunit", "benunits"])
def test_a_claiming_family_without_members_leaves_the_award_unchanged(key):
    family = {"would_claim_uc": {YEAR: True}}
    situation = {key: family if key == "benunit" else {"family": family}}
    award = adults_value(situation, "universal_credit")
    assert award == adults_value({}, "universal_credit") > 0


@pytest.mark.parametrize("key", ["household", "households"])
def test_a_household_flag_reaches_the_adult(key):
    home = {"property_purchased": {YEAR: True}}
    situation = {key: home if key == "household" else {"home": home}}
    assert not adults_value({}, "property_purchased")
    assert adults_value(situation, "property_purchased")


@pytest.mark.parametrize("ages", [(30, 35), (45, 18)])
@pytest.mark.parametrize("reverse", [False, True])
def test_inferred_family_matches_explicit_membership(ages, reverse):
    people = {
        str(age): {"age": {YEAR: age}} for age in (ages[::-1] if reverse else ages)
    }
    if 18 in ages:
        people["18"]["current_education"] = {YEAR: "UPPER_SECONDARY"}
    inferred = Simulation(situation={"people": people, "benunit": {}})
    explicit = Simulation(
        situation={"people": people, "benunit": {"members": list(people)}}
    )
    for name in (
        "benunit_weight",
        "esa_income",
        "housing_benefit",
        "income_support",
        "benefit_cap_reduction",
        "universal_credit",
        "household_benefits",
    ):
        (actual,) = inferred.calculate(name, YEAR)
        (expected,) = explicit.calculate(name, YEAR)
        assert actual == pytest.approx(expected, abs=0.01), name


def test_open_esa_report_only_pays_the_reporting_family():
    situation = {
        "people": {"adult": {"age": {YEAR: 30}, "esa_income_reported": {YEAR: 0.01}}},
        "benunits": {
            "empty": {},
            "claimant": {"members": ["adult"], "would_claim_uc": {YEAR: False}},
        },
    }
    simulation = Simulation(situation=situation)
    # No tariff or earnings. The sole claimant retains the whole penny.
    assert simulation.calculate("esa_income", YEAR) == pytest.approx(
        [0, 0.01], abs=0.01
    )
    assert simulation.calculate("esa_income", YEAR)[1] > 0


def two_people(kind, members):
    """Person 0 stands in ``kind`` "first", person 1 in "second"."""
    people = {name: {"age": {2026: 40}} for name in ("0", "1")}
    situation = {
        "people": people,
        "benunits": {"first": {"members": ["0"]}, "second": {"members": ["1"]}},
        "households": {"first": {"members": ["0"]}, "second": {"members": ["1"]}},
    }
    situation[kind]["first"]["members"] = members
    return situation


@pytest.mark.parametrize("kind", ["benunits", "households"])
@pytest.mark.parametrize("members", [0, "0", [0]])
def test_a_member_can_be_given_as_a_number(kind, members):
    simulation = Simulation(situation=two_people(kind, members))
    population = simulation.populations[kind[:-1]]
    assert list(population.ids) == ["first", "second"]
    assert list(population.members_entity_id) == [0, 1]


@pytest.mark.parametrize("kind", ["benunits", "households"])
@pytest.mark.parametrize("members", [1.5, {"0": 1}, 7, [7]])
def test_core_says_why_it_refuses_a_member(kind, members):
    with pytest.raises(SituationParsingError):
        Simulation(situation=two_people(kind, members))
