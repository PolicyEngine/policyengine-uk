"""Amounts in whole pence, for rules that turn on a single penny.

The model stores money in float32 pounds, which holds £10,608.52 as
10,608.51953125. Both functions return float64 pence.
"""

import numpy as np


def whole_pence(amount):
    """An amount in pounds to the nearest penny. This recovers any amount
    entered in whole pence below £131,072, where float32 values are less than
    a penny apart."""
    return np.round(np.asarray(amount, dtype=np.float64) * 100)


def pence_rounded_up(pence):
    """Pence with any fraction of a penny counted as a penny. A fraction below
    a millionth of a penny is arithmetic noise and is dropped."""
    return np.ceil(np.round(pence, 6))
