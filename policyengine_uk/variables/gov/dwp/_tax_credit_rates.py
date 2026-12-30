"""Tax credit amounts for a whole tax year, rounded as the regulations say.

The Tax Credits (Income Thresholds and Determination of Rates) Regulations 2002
(SI 2002/2008) regs 7 and 8 work out each element by the day. The annual rate is
divided by the days in the tax year, rounded up to the nearest penny, and
multiplied by the days in the relevant period.
"""

from calendar import isleap

import numpy as np


def days_in_tax_year(period):
    """The days from 6 April of the period's year to the next 5 April."""
    return 365 + isleap(period.start.year + 1)


def rounded_up(amount):
    """Round up to a whole number, past the error of 64-bit arithmetic."""
    return np.ceil(np.round(amount, 6))


def rounded_down(amount):
    """Round down to a whole number, past the error of 64-bit arithmetic."""
    return np.floor(np.round(amount, 6))


def element_for_year(annual_rate, period, award_days=None):
    """An element's maximum rate for the year (reg 7(3) and 8(3) Steps 1 and 2)."""
    days = days_in_tax_year(period)
    if award_days is None:
        award_days = days
    return rounded_up(annual_rate * 100 / days) * award_days / 100
