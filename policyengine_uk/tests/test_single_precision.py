"""The exact amounts that a stored 32-bit number stands for."""

import warnings

import numpy as np
from hypothesis import given
from hypothesis import strategies as st

from policyengine_uk.utils.single_precision import (
    lower_bound,
    upper_bound,
    whole_pence,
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
    assert whole_pence(np.float32(np.inf)) == np.inf


@given(st.integers(-13_107_200, 13_107_200))
def test_whole_pence_survive_storage(pence):
    assert whole_pence(np.float32(pence / 100)) == pence


@given(st.lists(st.integers(0, 1_300_000), min_size=1, max_size=5))
def test_whole_pence_survive_a_stored_total(amounts):
    # Up to five amounts of up to £13,000 each, added up in 32 bits.
    total = sum((np.float32(pence / 100) for pence in amounts), np.float32(0))
    assert whole_pence(total) == sum(amounts)


def test_zero_raises_no_underflow_warning():
    # The neighbours of zero are subnormal. Formulas call these helpers on
    # zero amounts, so they must not warn under numpy's "warn" error state.
    with warnings.catch_warnings(), np.errstate(all="warn"):
        warnings.simplefilter("error", RuntimeWarning)
        low, high = lower_bound(np.float32(0)), upper_bound(np.float32(0))
    assert low < 0 < high
    assert np.float32(low) == 0 and np.float32(high) == 0
