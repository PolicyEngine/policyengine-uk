"""The exact amounts that a stored 32-bit number stands for."""

import warnings

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from policyengine_uk.utils.single_precision import (
    exact_amount_if_unique,
    exact_difference,
    exact_pence,
    exact_weekly_pence,
    lower_bound,
    source_total,
    upper_bound,
)


@given(st.integers(-10_000_000, 10_000_000))
def test_the_range_holds_the_exact_amount_and_nothing_stored_differently(pence):
    amount = pence / 100
    stored = np.float32(amount)
    low, high = lower_bound(stored), upper_bound(stored)
    assert low <= amount <= high
    inside = np.linspace(low, high, 9)[1:-1]
    assert (inside.astype(np.float32) == stored).all()
    assert np.float32(np.nextafter(low, -np.inf)) < stored
    assert np.float32(np.nextafter(high, np.inf)) > stored


def test_an_infinite_amount_stays_infinite():
    assert upper_bound(np.float32(np.inf)) == np.inf
    assert exact_pence(np.float32(np.inf)) == np.inf
    assert exact_pence(np.float32(np.inf), np.inf) == np.inf
    assert exact_weekly_pence(np.float32(np.inf)) == np.inf


@given(st.integers(-13_107_200, 13_107_200))
def test_whole_pence_survive_storage(pence):
    assert exact_pence(np.float32(pence / 100)) == pence


@given(st.integers(10_000, 3_000_000), st.sampled_from([2, 3, 6]))
def test_a_fraction_of_a_penny_is_not_rounded_away(pence, people):
    share = pence / people
    stored = np.float32(share / 100)
    # Storage moves an amount by at most half a 32-bit step.
    assert abs(exact_pence(stored) - share) <= 50 * np.spacing(stored) + 1e-6
    # Worked out from its source, the share is exact.
    assert exact_pence(stored, share) == share


@given(st.integers(10_000, 3_000_000), st.integers(10_000, 3_000_000))
def test_a_supplied_amount_is_kept(supplied, worked_out):
    assert exact_pence(np.float32(supplied / 100), worked_out / 3) == supplied


@given(st.lists(st.integers(0, 25_000), min_size=1, max_size=5))
def test_whole_weekly_pence_survive_a_stored_total(weekly):
    # Up to five amounts of up to £250 a week, added up in 32 bits.
    total = sum((np.float32(pence * 52 / 100) for pence in weekly), np.float32(0))
    assert exact_weekly_pence(total) == 52 * sum(weekly)


def test_zero_raises_no_underflow_warning():
    # The neighbours of zero are subnormal. Formulas call these helpers on
    # zero amounts, so they must not warn under numpy's "warn" error state.
    with warnings.catch_warnings(), np.errstate(all="warn"):
        warnings.simplefilter("error", RuntimeWarning)
        low, high = lower_bound(np.float32(0)), upper_bound(np.float32(0))
        assert exact_pence(np.float32(0)) == exact_weekly_pence(np.float32(0)) == 0
        assert exact_pence(np.float32(0), 0) == 0
    assert low < 0 < high
    assert np.float32(low) == 0 and np.float32(high) == 0


def test_pennies_are_recovered_only_where_one_amount_fits():
    # £178,700.01 and £178,700.02 are the same 32-bit number, 178,700.015625,
    # so it stays as stored. Below £131,072 each penny has its own number.
    assert np.float32(178_700.01) == np.float32(178_700.02)
    stored = np.array([178_700.01, -178_700.01, 131_071.99, -75_516.70, 0])
    np.testing.assert_array_equal(
        exact_amount_if_unique(stored),
        [178_700.015625, -178_700.015625, 131_071.99, -75_516.70, 0],
    )


def test_a_difference_uses_pennies_only_where_every_amount_has_them():
    # £140,371.73 is stored as 140,371.734375. Taking off £40,371.73 to the
    # penny would leave £100,000.0044, which is stored as £100,000.0078.
    pay = np.array([140_371.73, 110_000.55], dtype=np.float32)
    pension = np.array([40_371.73, 10_000.55], dtype=np.float32)
    left = exact_difference(pay, pension).astype(np.float32)
    np.testing.assert_array_equal(left, [100_000, 100_000])


def test_an_amount_that_is_not_a_penny_stays_as_stored():
    # £50,270.005 is over a limit of £50,270, and two amounts in thirds of a
    # pound can add up to exactly £100,000. Neither may move to a penny.
    for amount in (50_270.005, 71_718.3333, 125.0125, 16_666.6667):
        stored = np.float32(amount)
        assert exact_amount_if_unique(stored) == stored


def test_reading_small_amounts_raises_no_underflow_warning():
    amounts = np.array([0, 1e-45, 1e-30], dtype=np.float32)
    with np.errstate(all="raise"):
        exact_amount_if_unique(amounts)
        exact_difference(amounts, np.zeros_like(amounts))


def test_source_pennies_across_float32_step_change():
    pounds = np.array([131_071.99, 131_072.00, 131_072.01, 131_072.02])
    stored = pounds.astype(np.float32)
    assert stored[2] == stored[3]
    np.testing.assert_array_equal(source_total(stored, pounds, pounds), pounds)
    # A different total remains authoritative.
    assert source_total(np.float32(131_073), 131_072, 131_072) == 131_073
