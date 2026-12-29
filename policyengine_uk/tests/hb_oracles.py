"""Independent Housing Benefit expectations for synthetic households."""

from fractions import Fraction
from math import floor

import numpy as np

HALF = Fraction(1, 2)


def exact_pounds(stored):
    """What a year's 32-bit amount stands for, in 64 bits: whole pence, or a
    whole-penny rent shared between up to six people, or else as stored."""
    stored = np.asarray(stored, dtype=float)
    exact, found = stored.copy(), np.zeros(stored.shape, dtype=bool)
    for people in range(1, 7):
        candidate = np.round(stored * 100 * people) / (100 * people)
        near = abs(candidate - stored) <= 2 * np.spacing(stored.astype(np.float32))
        exact = np.where(near & ~found, candidate, exact)
        found |= near
    return exact


def payable_hb(annual):
    """49.5p, or £25.74 a year, is the first weekly amount rounding up to 50p
    (regs 75, 80). Work out ``annual`` from exact_pounds."""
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
