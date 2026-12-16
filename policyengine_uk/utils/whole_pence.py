"""Round deductions and earnings in pence after removing binary noise."""

import numpy as np


def pence_rounded_up(pence):
    """Count a fraction as a penny. Drop noise below half a millionth of a penny."""
    return np.ceil(np.round(pence, 6))


def pence_rounded_down(pence):
    """Disregard a fraction without losing a whole penny to binary noise."""
    return np.floor(np.round(pence, 6))
