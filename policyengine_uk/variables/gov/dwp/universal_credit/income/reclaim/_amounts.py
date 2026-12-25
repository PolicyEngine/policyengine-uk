"""Penny arithmetic for UC Regulations 2013, regulations 6, 22 and 54A."""

import math
from fractions import Fraction

import numpy as np

from policyengine_uk.model_api import MONTH, set_input_dispatch_by_period


# £10 trillion. Larger amounts count as this, so sums fit in 64 bits.
MOST_PENCE = 10**15

# The Secretary of State's published determinations keep the £2,500 threshold
# for claims for a period beginning by 31 March 2027. The earliest of them on
# GOV.UK was made in March 2021, so the window opens in April 2021.
FIRST_CLAIM_MONTH = (2021, 4)
LAST_CLAIM_MONTH = (2027, 3)
# The taper fell on 24 November 2021 for assessment periods ending on or after
# that date (SI 2021/1283 reg. 1(2)). Claims in these two months use November,
# which taper_rate would read on 1 November, before the change.
TAPER_CHANGE_CLAIM_MONTHS = ((2021, 11), (2021, 12))


def is_reclaim_month(period):
    """Only whole calendar months in the supported new-claim window."""
    month = period.start.year, period.start.month
    return (
        period.unit == MONTH
        and period.size == 1
        and period.start.day == 1
        and FIRST_CLAIM_MONTH <= month <= LAST_CLAIM_MONTH
        and month not in TAPER_CHANGE_CLAIM_MONTHS
    )


def pence(pounds):
    """Recover whole pennies from the supplied currency amounts."""
    pennies = np.rint(pounds.astype(np.float64) * 100)
    return np.clip(pennies, -MOST_PENCE, MOST_PENCE).astype(np.int64)


def _ratio(rate):
    """The rate as a fraction, without the float noise of 0.55 - 0.1 or 1 / 3."""
    exact = Fraction(float(rate))
    simple = exact.limit_denominator(1_000_000)
    if abs(simple - exact) <= 4 * Fraction(math.ulp(float(rate))):
        return simple
    # Keep a rate such as 0.6666667 as written.
    return Fraction(repr(float(rate)))


def tapered(pennies, rate, *, inverse=False):
    """Round a reduction or inverse nil threshold half up, including exact ties."""
    ratio = 1 / _ratio(rate) if inverse else _ratio(rate)
    # Python's integers can't overflow, whatever the rate's denominator.
    product = pennies.astype(object) * ratio.numerator
    rounded = (product + ratio.denominator // 2) // ratio.denominator
    return np.minimum(rounded, MOST_PENCE).astype(np.int64)


def taper_rate(benunit, period, parameters):
    """The earnings taper in force on the first day of the assessment period.

    The parameter holds one rate for each year, taken on 30 April, so read the
    month's rate from the dates it was set for. A change made straight to the
    annual parameter, by a one-month reform key or a structural reform, wins.
    """
    from policyengine_uk.tax_benefit_system import projected_timelines

    annual = parameters(period).gov.dwp.universal_credit.means_test.reduction_rate
    system = benunit.simulation.tax_benefit_system
    timelines = getattr(system, "_projected_timelines", None) or projected_timelines()
    dated = timelines["gov.dwp.universal_credit.means_test.reduction_rate"]

    def on(day):
        return next(entry.value for entry in dated if entry.instant_str <= day)

    if annual != on(f"{period.start.year}-04-30"):
        return annual
    return on(str(period.start))


def set_assessment_input(holder, period, array, *args, **kwargs):
    """An annual total or span cannot identify an assessment month's facts."""
    if period.unit != MONTH or period.size != 1 or period.start.day != 1:
        raise ValueError("Supply each UC reclaim input for one calendar month.")
    return set_input_dispatch_by_period(holder, period, array, *args, **kwargs)
