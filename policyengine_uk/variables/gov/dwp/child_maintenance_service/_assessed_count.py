import numpy as np


def is_assessed_count(value, minimum, maximum=np.inf):
    """Whether a supplied count of children or nights is a possible one.

    The counts are stored as decimals, so that a fraction can be refused here.
    A whole-number variable would store -0.5 as 0 and 1.9 as 1. The check sees
    the stored 32-bit number, and a value close enough to a whole number is
    stored as that whole number: 51.999999 is stored as 52.
    """
    return (
        np.isfinite(value)
        & (value >= minimum)
        & (value <= maximum)
        & (value == np.floor(value))
    )
