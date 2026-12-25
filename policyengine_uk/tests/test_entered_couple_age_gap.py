"""A couple entered as one is a couple, whatever the age gap.

Without such an entry, a member 20 or more years younger than the claimant is
presumed to be their child (is_claimant_or_partner). A claimant and partner
claim together (Welfare Reform Act 2012 ss. 2 and 39).
"""

import numpy as np
import pytest

from policyengine_uk import Simulation

YEAR = 2026
ENTRIES = [{"is_married": True}, {"is_couple": True}, {"relation_type": "COUPLE"}]


def dated(values):
    return {name: {YEAR: value} for name, value in values.items()}


def situation(*families, reverse=False):
    """Families of (ages, family inputs, inputs for each person), one home each."""
    result = {"people": {}, "benunits": {}, "households": {}}
    for i, (ages, family, *inputs) in enumerate(families):
        names = [f"{i}_{j}" for j in range(len(ages))]
        inputs = inputs or [{}] * len(ages)
        for name, age, own in zip(names, ages, inputs):
            result["people"][name] = dated({"age": age, **own})
        order = names[::-1] if reverse else names
        result["benunits"][f"b{i}"] = {"members": order, **dated(family)}
        result["households"][f"h{i}"] = {
            "members": order,
            **dated(
                {
                    "region": "NORTH_EAST",
                    "tenure_type": "RENT_FROM_COUNCIL",
                    "rent": 6_000,
                    "council_tax": 1_500,
                }
            ),
        }
    return Simulation(situation=result)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", ENTRIES)
def test_an_entered_couple_gets_a_couples_universal_credit(entry, reverse):
    """Twelve months of the joint allowance for 25 or over and of the rent."""
    simulation = situation(((50, 29), entry), ((50, 31), entry), reverse=reverse)
    assert simulation.calculate("is_claimant_or_partner", YEAR).all()
    wide, narrow = simulation.calculate("universal_credit", YEAR)
    assert wide == narrow
    assert wide == pytest.approx(666.97 * 12 + 6_000, abs=0.01)


def test_the_partners_pay_counts():
    inputs = [{"employment_income": 20_000}, {"employment_income": 90_000}, {}]
    simulation = situation(((50, 29, 5), {"is_married": True}, *inputs))
    assert simulation.calculate("universal_credit", YEAR)[0] == 0
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1, 0]


@pytest.mark.parametrize("family", [{}, {"is_married": False}])
def test_without_the_entry_the_younger_is_presumed_a_child(family):
    simulation = situation(((50, 29), family))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


def test_one_familys_entry_leaves_the_others_alone():
    entered = ((50, 29), {"is_married": True})
    others = [((50, 29), {}), ((50, 29, 5), {}), ((40, 38), {}), ((30,), {})]
    together = situation(entered, *others)
    alone = situation(*others)
    for name in ("is_claimant_or_partner", "universal_credit", "household_net_income"):
        n = len(alone.calculate(name, YEAR))
        np.testing.assert_array_equal(
            together.calculate(name, YEAR)[-n:], alone.calculate(name, YEAR), name
        )


def test_the_eldest_other_adult_is_the_partner():
    simulation = situation(((60, 38, 25, 10), {"is_married": True}))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1, 0, 0]


def test_a_partner_found_by_the_other_rules_stays():
    """The flagged parent is the partner, though another adult is older."""
    flagged = [{"is_parent": True}, {}, {"is_parent": True}, {}]
    simulation = situation(((60, 39, 35, 5), {"is_married": True}, *flagged))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0, 1, 0]


def test_supplied_roles_win():
    roles = [{"is_claimant_or_partner": True}, {"is_claimant_or_partner": False}]
    simulation = situation(((50, 29), {"is_married": True}, *roles))
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


def test_no_other_adult_leaves_a_single_claimant():
    simulation = situation(
        ((40, 10), {"is_married": True}), ((30,), {"is_couple": True})
    )
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0, 1]


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("entry", ENTRIES)
def test_a_grown_child_is_never_the_partner_instead(entry, reverse):
    """A student of 19 beside a partner of 48, and one of 18 beside one of 29."""
    student = {"is_in_full_time_education": True}
    for ages in ((50, 48, 19), (50, 29, 18)):
        simulation = situation((ages, entry, {}, {}, student), reverse=reverse)
        assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [
            1,
            1,
            0,
        ], ages


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("family", [{}, {"relation_type": "SINGLE"}])
def test_a_single_parent_with_a_grown_daughter_does_not_move(family, reverse):
    simulation = situation(((50, 29), family), reverse=reverse)
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 0]


@pytest.mark.parametrize("reverse", [False, True])
def test_an_entry_of_a_couple_counts_beside_one_that_says_single(reverse):
    """Contradictory entries: one that says couple decides."""
    family = {"is_married": True, "relation_type": "SINGLE"}
    simulation = situation(((50, 29), family), reverse=reverse)
    assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1]


@pytest.mark.parametrize("reverse", [False, True])
def test_a_younger_head_and_an_elder_partner(reverse):
    """The younger is the stated head, so the elder is the partner by the
    other rules, with the entry or without it."""
    head = {"is_benunit_head": True}
    for family in ({}, {"is_married": True}):
        simulation = situation(((29, 50), family, head, {}), reverse=reverse)
        assert list(simulation.calculate("is_claimant_or_partner", YEAR)) == [1, 1]
