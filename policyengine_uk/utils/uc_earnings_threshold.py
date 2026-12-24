"""The earnings thresholds of Universal Credit's work-related requirements."""

import numpy as np
from policyengine_core.model_api import MONTHS_IN_YEAR, WEEKS_IN_YEAR


def year_at_earnings_threshold(weekly, year):
    """The year's pay, in pence, that just reaches a weekly earnings threshold.

    Regs. 90 and 99(6) turn the weekly amount into a monthly one, multiplying
    by 52 and dividing by 12, and reg. 6(1A) then disregards fractions of a
    pound. Both rules date from November 2015 (SI 2015/1754 regs. 2 and 4).
    Before that the regulations compared weekly earnings with the weekly
    amount, so 2015-16, read on 6 October 2015, does too.
    """
    # 64 bits, so that pence survive the arithmetic.
    weekly = np.asarray(weekly, dtype=np.float64)
    if year < 2016:
        return np.rint(weekly * WEEKS_IN_YEAR * 100)
    # The tenth of a penny keeps a whole number of pounds, stored a little low
    # as a 32-bit number, from losing a pound.
    monthly = np.floor(weekly * WEEKS_IN_YEAR / MONTHS_IN_YEAR + 0.001)
    return monthly * MONTHS_IN_YEAR * 100
