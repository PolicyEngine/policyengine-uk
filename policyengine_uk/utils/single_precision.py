"""The range of exact amounts that a stored 32-bit number stands for.

The model stores amounts as 32-bit floating-point numbers, so an exact half
penny can come out slightly low. A rule that rounds half pennies up can test
the highest amount its stored inputs allow instead.
"""

import numpy as np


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
