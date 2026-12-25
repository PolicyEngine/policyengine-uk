import numpy as np

# Pounds. Far below any step in the law, and small enough that a penny above
# the threshold gives an income larger than any award.
SMALLEST_STEP = 1e-6


def tariff_steps(excess, step):
    """How many steps of capital, counting any part of one, lie in ``excess``.

    ``excess`` is the capital above the threshold, never negative, and
    ``step`` a parameter, such as £250. A reform can set the step to nil (or
    below). Capital up to the threshold then still gives no income, and any
    capital above it gives a finite income too large to leave an award, as
    ever smaller steps do.
    """
    return np.ceil(excess / max(step, SMALLEST_STEP))
