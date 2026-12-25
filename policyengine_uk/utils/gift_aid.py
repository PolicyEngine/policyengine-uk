import numpy as np


def grossed_up_gift(gift, basic_rate):
    """The amount that leaves ``gift`` after income tax at the basic rate
    (ITA 2007 ss. 415 and 998).

    At a rate of 100% or more, which only a reform can set, no amount leaves
    anything after tax. A gift then has no grossed up amount and gets no
    relief, and the amount for no gift stays nil instead of 0 / 0.
    """
    if basic_rate >= 1:
        return np.zeros_like(gift)
    return gift / (1 - basic_rate)
