"""Penny arithmetic for UC Regulations 2013, regulations 6, 22 and 54A."""

from fractions import Fraction

import numpy as np

from policyengine_uk.model_api import MONTH, set_input_dispatch_by_period


def is_reclaim_month(period):
    """Only whole calendar months in the supported new-claim window."""
    month = period.start.year, period.start.month
    return (
        period.unit == MONTH
        and period.size == 1
        and period.start.day == 1
        and (2022, 4) <= month < (2023, 4)
    )


def pence(pounds):
    """Recover whole pennies from the supplied currency amounts."""
    return np.rint(pounds.astype(np.float64) * 100).astype(np.int64)


def tapered(pennies, rate, *, inverse=False):
    """Round a reduction or inverse nil threshold half up, including exact ties."""
    # A reform can compute 0.55 - 0.1 or 1 / 3. The nearest fraction in
    # millionths removes the float noise and keeps the products in 64 bits.
    ratio = Fraction(str(rate)).limit_denominator(1_000_000)
    if inverse:
        ratio = 1 / ratio
    return (pennies * ratio.numerator + ratio.denominator // 2) // ratio.denominator


def set_assessment_input(holder, period, array, *args, **kwargs):
    """An annual total or span cannot identify an assessment month's facts."""
    if period.unit != MONTH or period.size != 1 or period.start.day != 1:
        raise ValueError("Supply each UC reclaim input for one calendar month.")
    return set_input_dispatch_by_period(holder, period, array, *args, **kwargs)
