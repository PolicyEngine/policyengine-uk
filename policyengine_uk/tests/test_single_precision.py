"""The exact amounts that a stored 32-bit number stands for."""

import warnings
from decimal import Decimal

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from policyengine_uk.utils.single_precision import (
    exact_pence,
    exact_weekly_pence,
    lower_bound,
    round_half_up,
    upper_bound,
    written_decimal,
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


@given(st.integers(0, 999_999), st.integers(-6, 6))
def test_a_number_of_six_figures_comes_back_as_written(figures, power):
    written = Decimal(figures).scaleb(power)
    assert written_decimal(np.float32(float(written))) == written


def test_written_decimal_reads_the_32_bit_number():
    # As a 64-bit number the stored 0.7 is 0.699999988..., and x 0.85 would
    # fall below 0.595.
    share = written_decimal(np.float32([0.7]))
    assert share.tolist() == [Decimal("0.7")]
    assert round_half_up(share * Decimal("0.85") * 100).tolist() == [60]


def test_the_nearest_stored_numbers_to_a_half_stay_on_their_side():
    half = np.float32(0.5)
    around = [
        np.nextafter(half, np.float32(0)),
        half,
        np.nextafter(half, np.float32(1)),
    ]
    assert round_half_up(written_decimal(around)).tolist() == [0, 1, 1]


def test_written_decimal_keeps_the_shape_and_takes_no_firms():
    assert written_decimal(np.float32([[1, 2], [2, 1]])).tolist() == [[1, 2], [2, 1]]
    assert round_half_up(written_decimal(np.float32([]))).shape == (0,)
