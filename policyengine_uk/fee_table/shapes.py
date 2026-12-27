"""The four shapes of a fee table row, as pure functions of arrays.

Each takes the row's numbers (already read from the parameters for the
period) and the firm's units, and returns the amount the firm pays before the
in-force switch, the nation filter and the row's conditions are applied.
"""

import numpy as np


def flat(amount, units):
    """A fixed amount for each unit: a fee per filing, a charge per item."""
    return amount * np.asarray(units, dtype=float)


def rate(rate_, base, exempt_below=None):
    """A rate on a base, with nothing due where the base is below the
    exemption threshold, if the row has one."""
    base = np.asarray(base, dtype=float)
    due = rate_ * base
    if exempt_below is None:
        return due
    return np.where(base < exempt_below, 0.0, due)


def share(total, base, sector_base):
    """The firm's share of a published total, in proportion to its part of
    the sector's base. A sector base of 0 gives 0, not an error."""
    base = np.asarray(base, dtype=float)
    if sector_base <= 0:
        return np.zeros_like(base)
    return total * base / sector_base


def tier(tier_by_measure, combine):
    """The tier from each measure's tier. ``lowest`` gives the lowest tier
    any measure reaches: the firm is in a tier if any one test puts it there
    (the tests are joined by OR). ``highest`` needs every test to be met
    (AND)."""
    stacked = np.vstack([np.asarray(t) for t in tier_by_measure])
    return stacked.min(axis=0) if combine == "lowest" else stacked.max(axis=0)


def banded(amounts_by_tier, tiers, units):
    """The amount for the firm's tier (1 is the first) for each unit. A tier
    of 0, which only a scale whose first threshold is above every value
    gives, pays nothing."""
    tiers = np.asarray(tiers, dtype=int)
    padded = np.concatenate([[0.0], np.asarray(amounts_by_tier, dtype=float)])
    return padded[np.clip(tiers, 0, len(amounts_by_tier))] * np.asarray(
        units, dtype=float
    )
