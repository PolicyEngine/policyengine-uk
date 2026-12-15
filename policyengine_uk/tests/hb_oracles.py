"""Independent Housing Benefit expectations for synthetic households."""

from fractions import Fraction
from math import floor

import numpy as np

HALF = Fraction(1, 2)


def to_the_penny(stored):
    """A year's 32-bit amount to the nearest penny, in 64 bits."""
    return np.round(np.asarray(stored, dtype=float), 2)


def payable_hb(annual):
    """49.5p, or £25.74 a year, is the first weekly amount rounding up to 50p
    (regs 75, 80). Work out ``annual`` from amounts to the penny."""
    return np.where(np.round(annual, 6) >= 25.74, annual, 0)


def hb_share(annual, shares):
    """Each share of one deduction, to the nearest penny a week, half up (reg
    74(5)), in exact fractions.

    Statutory deductions are whole pence a week and the tests' shares are
    ratios of small whole numbers, so this recovers both from the model's
    32-bit numbers before it multiplies them."""
    pence = round(float(annual) * 100 / 52)
    assert abs(float(annual) * 100 / 52 - pence) < 0.01, annual
    result = []
    for value in np.atleast_1d(shares):
        share = Fraction(float(value)).limit_denominator(100)
        assert abs(share - Fraction(float(value))) < Fraction(1, 10**6), value
        rounded = float(Fraction(floor(pence * share + HALF) * 52, 100))
        result.append(float(annual) if share == 1 else rounded)
    return np.array(result)


def shared_hb_deductions(sim, amounts, shares):
    """Sum each family's rounded shares of the household's person amounts."""
    people = sim.populations["household"].members_entity_id
    families = sim.populations["benunit"].members_entity_id
    homes = np.empty(len(shares), dtype=int)
    homes[families] = people
    expected = np.zeros(len(shares))
    for person in np.flatnonzero(amounts):
        home = homes == people[person]
        expected[home] += hb_share(amounts[person], shares[home])
    return expected
