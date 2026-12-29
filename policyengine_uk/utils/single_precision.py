"""The exact amounts that a stored 32-bit number stands for.

The model stores amounts as 32-bit floating-point numbers, so an exact half
penny can come out slightly low. A rule that rounds half pennies up can work in
the pence its stored inputs stand for, or test the highest amount they allow.
"""

from decimal import Decimal

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR

# Multiplying two stored numbers and adding a few more moves the result by up
# to this many 32-bit steps.
STEPS = 4


def whole_pence(amount):
    """Compare a calculated amount and its limit to the nearest penny."""
    return np.rint(np.asarray(amount, dtype=np.float64) * 100)


def exact_pence(stored, worked_out=None):
    """The number of pence that a stored 32-bit amount stands for, in 64 bits.

    That is a whole number of pence where 32-bit storage turns that number
    into ``stored``. Otherwise it is ``worked_out``, the same amount worked
    out in pence from its sources, where ``stored`` is within a few 32-bit
    steps of it. A supplied or reformed amount need not be. Otherwise it is
    the stored amount itself, so a genuine fraction of a penny stays one.
    """
    stored = np.asarray(stored, dtype=np.float32)
    pence = stored.astype(np.float64) * 100
    if worked_out is not None:
        # An infinite amount has no next number, and stays as it is. The step
        # at zero is subnormal, which numpy reports as an underflow.
        with np.errstate(invalid="ignore", under="ignore"):
            near = np.abs(worked_out - pence) <= 100 * STEPS * np.spacing(stored)
        pence = np.where(near, worked_out, pence)
    whole = np.round(stored.astype(np.float64) * 100)
    return np.where((whole / 100).astype(np.float32) == stored, whole, pence)


def exact_amount(stored):
    """The amount in pounds that a stored 32-bit amount stands for, in 64 bits."""
    return exact_pence(stored) / 100


def exact_weekly_pence(stored):
    """The pence that a stored annual amount stands for, where the rules set
    it in whole pence a week."""
    weeks = np.round(np.asarray(stored, dtype=np.float64) * 100 / WEEKS_IN_YEAR)
    return exact_pence(stored, weeks * WEEKS_IN_YEAR)


def written_decimal(stored):
    """The shortest decimal that 32-bit storage turns into ``stored``, as an
    array of ``Decimal``.

    This is the number a caller wrote, wherever it has at most six significant
    figures and often where it has more: 0.7 is stored as 0.699999988 and comes
    back as 0.7. Work on it is exact, so a legal boundary needs no tolerance.
    """
    stored = np.asarray(stored, dtype=np.float32)
    # Each different number is converted once: most firms hold the same few.
    numbers, position = np.unique(stored.ravel(), return_inverse=True)
    decimals = np.array([Decimal(str(number)) for number in numbers], dtype=object)
    return decimals[position].reshape(stored.shape)


def round_half_up(decimals):
    """Exact ``Decimal`` values to the nearest whole number, halves upwards."""
    return np.floor(decimals + Decimal("0.5"))


def lower_bound(amount):
    """Halfway to the 32-bit number below ``amount``."""
    return _halfway(amount, -np.inf)


def upper_bound(amount):
    """Halfway to the 32-bit number above ``amount``."""
    return _halfway(amount, np.inf)


def _halfway(amount, towards):
    stored = np.asarray(amount, dtype=np.float32)
    # Next to zero the neighbour is subnormal, which numpy reports as an
    # underflow. The value is still the right neighbour, so the underflow is
    # expected here.
    with np.errstate(under="ignore"):
        neighbour = np.nextafter(stored, np.float32(towards))
    return (stored.astype(np.float64) + neighbour) / 2
