"""The exact amounts that a stored 32-bit number stands for.

The model stores amounts as 32-bit floating-point numbers, so an exact half
penny can come out slightly low. A rule that rounds half pennies up can work
in whole pence, or test the highest amount its stored inputs allow.
"""

import numpy as np


def whole_pence(amount):
    """The nearest whole number of pence, as a 64-bit number.

    A 32-bit number is less than half a penny from the amount it stores up to
    £131,072, so this recovers an amount that is a whole number of pence.
    """
    return np.round(np.asarray(amount, dtype=np.float64) * 100)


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
