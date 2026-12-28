"""A true-or-false input on a family or household given without members
reaches the people's own family or household.

policyengine-core puts each person in a group of their own when the situation
lists no members, and the group's inputs should follow them there.
policyengine-core 3.49.19 to 3.49.21 drop the true-or-false ones and raise
nothing, so a family entered as not claiming Universal Credit was awarded it.
3.49.22 keeps them (PolicyEngine/policyengine-core#829).
"""

import pytest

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
