"""Whose income the option for a household-based Child Benefit charge counts.

``gov.contrib.conservatives.cb_hitc_household`` charges on the combined income
of the benefit unit. Spring Budget 2024, which planned the change, compares "a
household with two parents each earning £49,000" with one where one parent
earns more. A lodger, or a grown child with a family, is another benefit unit,
and their income does not count.

The charge is a hundredth of the year's Child Benefit for each £200 of income
over £60,000, up to all of it at £80,000 (ITEPA 2003 s. 681C). Child Benefit
of £1,406.60 counts as £1,406.
"""

import pytest

from policyengine_uk import Simulation

YEAR = 2026
CHILD_BENEFIT = 1_406.60


def charges(*homes):
    """The total charge on each family. A home is a list of families, and a
    family is a list of adults' pay with whether it has a child."""
    people, benunits, households, families = {}, {}, {}, []
    for h, home in enumerate(homes):
        residents = []
        for f, (pay, has_child) in enumerate(home):
            members = [f"{h} {f} adult {i}" for i in range(len(pay))]
            for name, amount in zip(members, pay):
                people[name] = {"age": {YEAR: 40}, "employment_income": {YEAR: amount}}
            if has_child:
                members.append(f"{h} {f} child")
                people[members[-1]] = {"age": {YEAR: 4}}
            benunits[f"family {h} {f}"] = {
                "members": members,
                "child_benefit": {YEAR: CHILD_BENEFIT * has_child},
            }
            families.append(f"family {h} {f}")
            residents += members
        households[f"home {h}"] = {"members": residents}
    simulation = Simulation(
        situation={"people": people, "benunits": benunits, "households": households},
        reform={
            "gov.contrib.conservatives.cb_hitc_household": {
                "2025-01-01.2030-12-31": True
            }
        },
    )
    charge = simulation.calculate("CB_HITC", YEAR, map_to="benunit")
    return dict(zip(families, charge.tolist()))


@pytest.mark.parametrize(
    "pay, charge",
    [
        ((30_000, 30_000), 0),
        ((35_000, 35_000), 703),
        ((45_000, 25_000), 703),
        ((40_000, 40_000), 1_406),
        ((45_000, 40_000), 1_406),
        ((45_000,), 0),
        ((70_000,), 703),
    ],
)
def test_a_couples_incomes_count_together(pay, charge):
    assert list(charges([(pay, True)]).values()) == [charge]


def test_another_family_in_the_home_changes_nothing():
    lone_parent = ((45_000,), True)
    lodger = ((40_000,), False)
    couple = ((35_000, 35_000), True)
    together = charges([lone_parent, lodger], [couple, couple])
    apart = charges([lone_parent], [lodger], [couple], [couple])
    assert list(together.values()) == [0, 0, 703, 703]
    assert list(apart.values()) == list(together.values())
