"""Wealth ranks split ties by a fixed hash of household_id (#2579, #2617)."""

import itertools
from fractions import Fraction
from math import ceil

import numpy as np
import pytest

from policyengine_uk import Simulation
from policyengine_uk.utils.stochastic import splitmix64_uniform
from policyengine_uk.variables.household.wealth.household_wealth_decile import (
    WEALTH_TIE_SALT,
    deciles_in_order,
    household_wealth_decile,
)


def ids_in_hash_order(count):
    """Household ids whose fixed-hash order is their row order.

    With these ids, a tie splits in row order, so a test can state the
    expected deciles row by row.
    """
    ids = np.arange(count * 20)
    return ids[np.argsort(splitmix64_uniform(ids, salt=WEALTH_TIE_SALT))][:count]


class FakeHousehold:
    # The formula asks its simulation whether it holds only some households.
    simulation = None

    def __init__(self, wealth, weights, sizes, ids=None):
        self.values = {
            "total_wealth": np.array(wealth, dtype=float),
            "household_weight": np.array(weights, dtype=float),
            "household_count_people": np.array(sizes),
            "household_id": np.array(
                ids_in_hash_order(len(wealth)) if ids is None else ids, dtype=int
            ),
        }

    def __call__(self, variable, period):
        return self.values[variable]


def test_zero_wealth_ties_fill_the_bottom_deciles():
    # Fifty equally weighted people: each five successive households fill
    # one decile, including the fifteen households with zero wealth. The
    # default ids put the tied households in hash order = row order.
    household = FakeHousehold([0] * 15 + list(range(1, 36)), [1] * 50, [1] * 50)

    result = household_wealth_decile.formula(household, 2026, None)

    np.testing.assert_array_equal(result, np.repeat(np.arange(1, 11), 5))


@pytest.mark.parametrize(
    "wealth, weights, sizes, expected",
    [
        # Cumulative person weights 1, 2, 4, 10 out of 10 determine deciles.
        ([0, 0, 0, 10], [1, 1, 2, 6], [1, 1, 1, 1], [1, 2, 4, 10]),
        # Sorting must restore original rows, retaining hash order within ties.
        ([10, 0, 0, 0], [6, 1, 1, 2], [1, 1, 1, 1], [10, 1, 2, 4]),
        # The same effective weights, factored through household sizes.
        ([0, 0, 0, 10], [1, 1, 1, 1], [1, 1, 2, 6], [1, 2, 4, 10]),
        # Unique wealth retains cumulative endpoint ranks 6, 1, 10, 3.
        ([30, 10, 40, 20], [3, 1, 4, 2], [1, 1, 1, 1], [6, 1, 10, 3]),
        # Negative households still count in the population before masking.
        ([0, -5, 10, -5, 0], [1, 1, 4, 2, 2], [1, 1, 1, 1, 1], [4, -1, 10, -1, 6]),
        # Indivisible records with large weights can still skip deciles.
        ([0, 0, 0], [7, 2, 1], [1, 1, 1], [7, 9, 10]),
    ],
    ids=[
        "unequal_weights",
        "original_row_mapping",
        "household_sizes",
        "unique_wealth",
        "negative_wealth",
        "indivisible_weights",
    ],
)
def test_person_weighted_wealth_ranks(wealth, weights, sizes, expected):
    household = FakeHousehold(wealth, weights, sizes)

    for _ in range(2):
        result = household_wealth_decile.formula(household, 2026, None)
        np.testing.assert_array_equal(result, expected)
        np.testing.assert_array_equal(household.values["total_wealth"], wealth)


def test_zero_total_weight_still_raises():
    household = FakeHousehold([0, 0], [0, 0], [1, 1])

    with pytest.raises(ZeroDivisionError, match="zero total weight"):
        household_wealth_decile.formula(household, 2026, None)


def test_tied_households_keep_their_decile_when_rows_are_shuffled():
    # A direct call of the formula. A simulation built from data holds its
    # households in household_id order, whatever the order of the rows.
    ids = np.arange(1000, 1050) * 7
    wealth = [0] * 15 + list(range(1, 36))
    household = FakeHousehold(wealth, [1] * 50, [1] * 50, ids)
    by_id = dict(zip(ids, household_wealth_decile.formula(household, 2026, None)))

    order = np.random.default_rng(0).permutation(50)
    shuffled = FakeHousehold(np.array(wealth)[order], [1] * 50, [1] * 50, ids[order])
    result = household_wealth_decile.formula(shuffled, 2026, None)

    assert dict(zip(ids[order], result)) == by_id
    # The fifteen £0 households still fill deciles 1 to 3, five each.
    zero_deciles = [by_id[i] for i in ids[:15]]
    assert sorted(zero_deciles) == [1] * 5 + [2] * 5 + [3] * 5


def test_tie_order_does_not_follow_household_id_order():
    # Issue #2617. Row order and household_id order agree here, as they do in
    # a simulation built from data, so a rule that follows either one would
    # put the lowest ids in decile 1.
    ids = np.arange(20)
    household = FakeHousehold([0] * 20, [1] * 20, [1] * 20, ids)

    result = household_wealth_decile.formula(household, 2026, None)

    assert not np.array_equal(result, np.sort(result))


def test_zero_weight_household_gets_a_decile_of_at_least_1():
    # Issue #2617: a zero-weight household at the start of the order
    # used to get decile 0, outside the 1 to 10 range.
    for ids in ([0, 1, 2], [1, 0, 2], [5, 9, 3]):
        household = FakeHousehold([0, 0, 5], [0, 1, 1], [1, 1, 1], ids)

        result = household_wealth_decile.formula(household, 2026, None)

        assert result.min() >= 1
        assert result[2] == 10


def test_fractional_weights_give_the_same_deciles_in_any_row_order():
    # In float64, 0.1 + 0.2 is just over 0.3, so adding the weights with
    # rounding, in row order, moved a household at a decile's edge when the rows
    # moved.
    ids = np.array([3, 1, 2, 0])
    weights = np.array([0.1, 0.2, 0.3, 0.4])
    results = set()
    for order in itertools.permutations(range(4)):
        rows = list(order)
        household = FakeHousehold([0] * 4, weights[rows], [1] * 4, ids[rows])
        result = household_wealth_decile.formula(household, 2026, None)
        results.add(tuple(result[np.argsort(ids[rows])]))
    assert len(results) == 1


@pytest.mark.parametrize("scale", [1, 2.0**-52])
def test_a_household_that_ends_on_a_deciles_edge_stays_in_it(scale):
    # In order of wealth the weights are 2**52, 1, 2**52 and 1. The second
    # household ends at 2**52 + 1 of 2**53 + 2, which is half: decile 5. Added
    # with rounding, in that order, the total loses 2 and the share passes half.
    weights = np.array([1, 1, 2.0**52, 2.0**52]) * scale
    household = FakeHousehold([1, 3, 0, 2], weights, [1] * 4)

    result = household_wealth_decile.formula(household, 2026, None)

    np.testing.assert_array_equal(result, [5, 10, 5, 10])


def test_a_household_just_past_a_deciles_edge_is_in_the_next():
    # The second household ends at 2**52 + 1 of 2**53, just over half.
    household = FakeHousehold([0, 1, 2], [2.0**52, 1, 2.0**52 - 1], [1] * 3)

    result = household_wealth_decile.formula(household, 2026, None)

    np.testing.assert_array_equal(result, [5, 6, 10])


@pytest.mark.parametrize("stored", [np.float32, np.float64])
def test_deciles_match_sums_in_fractions(stored):
    # The same rule in Python's fractions, which are exact: the decile is ten
    # times the cumulative share of people, rounded up. Weights of a few tenths
    # put many households on a decile's edge or next to it.
    random = np.random.default_rng(0)
    for count in (1, 2, 5, 10, 50):
        for _ in range(40):
            weights = (random.integers(0, 10, count) / 10).astype(stored)
            weights[0] = 0.5
            sizes = random.integers(1, 5, count)
            people = [Fraction(float(w)) * int(n) for w, n in zip(weights, sizes)]
            endings = itertools.accumulate(people)
            expected = [max(ceil(10 * end / sum(people)), 1) for end in endings]
            assert deciles_in_order(weights, sizes) == expected


@pytest.mark.parametrize("sizes, expected", [([1, 1], [5, 10]), ([2, 1], [7, 10])])
def test_weights_near_the_largest_float_do_not_overflow(sizes, expected):
    # Two thirds of people end in the seventh decile.
    household = FakeHousehold([0, 1], [1e308, 1e308], sizes)

    result = household_wealth_decile.formula(household, 2026, None)

    np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("weight", [np.nan, np.inf])
def test_a_weight_that_is_not_finite_raises(weight):
    household = FakeHousehold([0, 1], [1, weight], [1, 1])

    with pytest.raises(ValueError, match="not finite"):
        household_wealth_decile.formula(household, 2026, None)


def test_deciles_on_an_edge_in_a_simulation():
    # The simulation stores weights as 32-bit numbers, which hold these exactly.
    simulation = Simulation(
        situation={
            "people": {f"person_{n}": {"age": {2026: 40}} for n in range(4)},
            "households": {
                f"household_{n}": {
                    "members": [f"person_{n}"],
                    "household_id": {2026: n + 1},
                    "total_wealth": {2026: wealth},
                    "household_weight": {2026: weight},
                }
                for n, (wealth, weight) in enumerate(
                    [(1, 1), (3, 1), (0, 2.0**52), (2, 2.0**52)]
                )
            },
        }
    )

    result = simulation.calculate("household_wealth_decile", 2026)

    np.testing.assert_array_equal(result, [5, 10, 5, 10])


def test_ids_that_share_a_hash_are_ranked_by_id():
    # The hash keeps 53 bits and holds values near 1 at one number, so two ids
    # can share it. These two do.
    pair = np.array([11_531_661, 14_944_483])
    hashes = splitmix64_uniform(pair, salt=WEALTH_TIE_SALT)
    assert hashes[0] == hashes[1] and pair[0] < pair[1]
    for ids, expected in ((pair, [5, 10]), (pair[::-1], [10, 5])):
        household = FakeHousehold([0, 0], [1, 1], [1, 1], ids)
        result = household_wealth_decile.formula(household, 2026, None)
        np.testing.assert_array_equal(result, expected)


@pytest.mark.parametrize("salt", range(WEALTH_TIE_SALT))
def test_tie_order_is_independent_of_the_models_draws(salt):
    # The draws for Universal Credit deductions, the Warm Home Discount,
    # birthdays and student loans use salts 0 to 3 on identifiers that can equal
    # household_id. With an order that follows a draw, the households whose draw
    # is under 0.4 would all fall in the bottom four deciles.
    ids = np.arange(5_000)
    household = FakeHousehold([0] * 5_000, [1] * 5_000, [1] * 5_000, ids)
    decile = household_wealth_decile.formula(household, 2026, None)
    drawn = splitmix64_uniform(ids, salt=salt) < 0.4
    for number in range(1, 11):
        # 500 households in each decile: four standard errors are 0.088.
        assert abs(drawn[decile == number].mean() - 0.4) < 0.09
