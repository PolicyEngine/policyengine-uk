"""Universal Credit's lower health element, until 3 April 2017 (issue #3501).

UC Regs 2013 regs 27, 29(4) and 36 as in force on 15 April 2015 and 2016:
126.11 a month for limited capability for work and 315.60 for limited
capability for work-related activity, one element an award, and the carer
element (150.39) in place of the lower one for a claimant who is a carer. SI
2017/204 ended the lower element for new claims.

By hand for a single person of 35 in 2015-16: (317.82 + 126.11) x 12 =
5,327.16.
"""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation

LCW, LCWRA, CARER = 126.11, 315.60, 150.39
STANDARD = {1: 317.82, 2: 498.89}
# A claimant's facts: limited capability for work, for related activity, carer.
KINDS = {
    "well": (False, False, False),
    "carer": (False, False, True),
    "lcw": (True, False, False),
    "lcw carer": (True, False, True),
    "lcwra": (True, True, False),
}


def expected(kinds):
    """The monthly maximum amount without a child or rent."""
    facts = [KINDS[kind] for kind in kinds]
    total = STANDARD[len(kinds)] + CARER * sum(carer for _, _, carer in facts)
    if any(activity for _, activity, _ in facts):
        return total + LCWRA
    if any(work and not carer for work, _, carer in facts):
        return total + LCW
    return total


def simulate(families, year, reform=None):
    people, benunits, households = {}, {}, {}
    for i, kinds in enumerate(families):
        members = [f"a{i}_{j}" for j in range(len(kinds))]
        for name, kind in zip(members, kinds):
            work, activity, carer = KINDS[kind]
            people[name] = {
                "age": {year: 35},
                "uc_limited_capability_for_work": {year: work},
                "uc_limited_capability_for_WRA": {year: activity},
                "uc_has_regular_and_substantial_caring_responsibilities": {year: carer},
            }
        # Another family in the home, with limited capability of its own.
        people[f"o{i}"] = {
            "age": {year: 40},
            "uc_limited_capability_for_work": {year: True},
            "uc_limited_capability_for_WRA": {year: False},
        }
        benunits[f"b{i}"] = {
            "members": members,
            "would_claim_uc": {year: True},
            "partners_care_for_same_severely_disabled_person": {year: False},
        }
        benunits[f"ob{i}"] = {"members": [f"o{i}"], "would_claim_uc": {year: True}}
        households[f"h{i}"] = {
            "members": [*members, f"o{i}"],
            "region": {year: ["LONDON", "WALES", "SCOTLAND"][i % 3]},
        }
    situation = {"people": people, "benunits": benunits, "households": households}
    return Simulation(situation=situation, reform=reform)


FAMILIES = [
    list(kinds) for size in (1, 2) for kinds in itertools.product(KINDS, repeat=size)
]


@pytest.mark.parametrize("year", [2015, 2016])
def test_each_single_person_and_couple(year):
    simulation = simulate(FAMILIES, year)
    maximum = simulation.calculate("uc_maximum_amount", year)
    np.testing.assert_allclose(
        maximum[::2], [12 * expected(kinds) for kinds in FAMILIES], atol=0.01
    )
    np.testing.assert_allclose(maximum[1::2], 5_327.16, atol=0.01)


@pytest.mark.parametrize("year", [2017, 2020, 2025])
def test_no_element_from_2017_18(year):
    simulation = simulate(FAMILIES, year)
    assert (simulation.calculate("uc_LCW_element", year) == 0).all()


def test_the_award_by_hand():
    simulation = simulate([["lcw"]], 2015)
    award = simulation.calculate("universal_credit", 2015)[0]
    assert award == pytest.approx(5_327.16, abs=0.01)


def test_waiting_for_the_higher_element_does_not_bring_the_lower_one():
    """Reg. 28(1): neither element is included until the waiting period ends.
    Entered as a higher element of nil. Monthly amounts for 2015-16:

    - one person, waiting: 317.82;
    - a couple, one waiting and one well: 498.89;
    - a couple, one waiting and one with the lower element: 498.89 + 126.11;
    - a couple, one waiting and one with a lower element and the carer
      element, which replaces it: 498.89 + 150.39.
    """
    families = [["lcwra"], ["lcwra", "well"], ["lcwra", "lcw"], ["lcw carer", "lcwra"]]
    simulation = simulate(families, 2015)
    nil = np.zeros(2 * len(families))
    simulation.set_input("uc_LCWRA_element", 2015, nil)
    maximum = simulation.calculate("uc_maximum_amount", 2015)[::2]
    monthly = [317.82, 498.89, 625.00, 649.28]
    np.testing.assert_allclose(maximum, 12 * np.array(monthly), atol=0.01)


def test_a_child_with_limited_capability_brings_no_element():
    simulation = Simulation(
        situation={
            "people": {
                "parent": {"age": {2015: 35}},
                "child": {
                    "age": {2015: 15},
                    "uc_limited_capability_for_work": {2015: True},
                    "uc_limited_capability_for_WRA": {2015: False},
                },
            },
            "benunits": {"b": {"members": ["parent", "child"]}},
            "households": {"h": {"members": ["parent", "child"]}},
        }
    )
    assert simulation.calculate("uc_LCW_element", 2015)[0] == 0


def test_a_reform_can_bring_it_back():
    path = "gov.dwp.universal_credit.elements.limited_capability_for_work.amount"
    simulation = simulate([["lcw"], ["lcwra"]], 2025, {path: {"2025": 100}})
    paid = simulation.calculate("uc_LCW_element", 2025)[::2]
    np.testing.assert_allclose(paid, [1_200, 0], atol=0.01)
