"""rank_members: exact, by key, and free of the order people are listed."""

import itertools

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.rank_members import rank_members

YEAR = "2026"
# Family, condition, first key, second key, head. The amounts differ by less
# than 32-bit rounding keeps once a second key is folded into the first.
PEOPLE = {
    "anna": ("one", True, -70_000, -42, False),
    "ben": ("one", True, -70_000, -38, True),
    "cat": ("one", False, -90_000, -50, False),
    "dan": ("two", True, 0, -30, False),
    "eve": ("two", True, 0, -30, True),
    "fay": ("two", True, -1, -20, False),
}
EXPECTED = {"anna": 0, "ben": 1, "cat": -1, "dan": 2, "eve": 1, "fay": 0}


@pytest.mark.parametrize("order", list(itertools.permutations(PEOPLE))[::60])
def test_ranks_by_each_key_then_the_head_in_any_order(order):
    simulation = Simulation(
        situation={
            "people": {
                name: {"age": {YEAR: 40}, "is_benunit_head": {YEAR: PEOPLE[name][4]}}
                for name in order
            },
            "benunits": {
                unit: {"members": [n for n in order if PEOPLE[n][0] == unit]}
                for unit in ("one", "two")
            },
            "households": {"home": {"members": list(order)}},
        }
    )
    simulation.calculate("is_benunit_head", YEAR)
    person = simulation.populations["person"]
    condition, amount, age = (
        np.array([PEOPLE[name][i] for name in order]) for i in (1, 2, 3)
    )
    period = simulation.get_holder("is_benunit_head").get_known_periods()[0]
    ranks = rank_members(person, period, condition, amount, age)
    assert dict(zip(order, ranks.tolist())) == EXPECTED
