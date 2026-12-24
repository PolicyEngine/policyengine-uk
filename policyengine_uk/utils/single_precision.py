"""The exact amounts that a stored 32-bit number stands for.

The model stores amounts as 32-bit floating-point numbers, so an exact half
penny can come out slightly low. A rule that rounds half pennies up can work in
the pence its stored inputs stand for, or test the highest amount they allow.
"""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR

# Multiplying two stored numbers and adding a few more moves the result by up
# to this many 32-bit steps.
STEPS = 4

# Adding two stored numbers in 32 bits moves the result by up to this many: half
# a step for each number, and half for rounding the sum.
STEPS_OF_A_SUM = 1.5


def whole_pence(amount):
    """Compare a calculated amount and its limit to the nearest penny."""
    return np.rint(np.asarray(amount, dtype=np.float64) * 100)


def exact_pence(stored, worked_out=None):
    """The number of pence that a stored 32-bit amount stands for, in 64 bits.

    That is a whole number of pence where 32-bit storage turns that number
    into ``stored``. Otherwise it is ``worked_out``, the same amount worked
    out in pence from its sources, where ``stored`` is within a few 32-bit
    steps of it. A supplied or reformed amount need not be. Otherwise it is
    the stored amount itself, so a genuine fraction of a penny stays one.
    """
    stored = np.asarray(stored, dtype=np.float32)
    pence = stored.astype(np.float64) * 100
    if worked_out is not None:
        # An infinite amount has no next number, and stays as it is. The step
        # at zero is subnormal, which numpy reports as an underflow.
        with np.errstate(invalid="ignore", under="ignore"):
            near = np.abs(worked_out - pence) <= 100 * STEPS * np.spacing(stored)
        pence = np.where(near, worked_out, pence)
    whole = np.round(stored.astype(np.float64) * 100)
    return np.where((whole / 100).astype(np.float32) == stored, whole, pence)


def exact_amount(stored):
    """The amount in pounds that a stored 32-bit amount stands for, in 64 bits."""
    return exact_pence(stored) / 100


def exact_amount_if_unique(stored):
    """The whole-penny amount that a stored amount stands for, where only one
    does, in 64 bits.

    An amount a formula worked out in 32 bits, such as pay plus statutory pay,
    can be a 32-bit step off its penny, so the nearest penny within
    ``STEPS_OF_A_SUM`` steps counts. An amount further from a penny is a genuine
    fraction, and stays as stored.

    From £131,072 the steps are wider than a penny, so a stored amount can
    stand for two whole-penny amounts. It then stays as stored, which is
    within half a step of either. Use this for amounts that are added before a
    limit is tested, and exact_difference for amounts that are subtracted.
    """
    wide = np.asarray(stored, dtype=np.float32).astype(np.float64)
    step = _step(stored)
    pennies = np.round(wide * 100) / 100
    # An infinite amount has no step, and stays as it is.
    with np.errstate(invalid="ignore"):
        snap = (step < 0.01) & (np.abs(wide - pennies) <= STEPS_OF_A_SUM * step)
    return np.where(snap, pennies, wide)


def exact_difference(amount, *deductions):
    """``amount`` less ``deductions``, from the whole pennies they stand for.

    Where one of them can stand for two whole-penny amounts, subtract them all
    in 32 bits as stored. Taking the pennies of the others alone would bring
    out the error in that one, which 32-bit rounding tends to absorb. With
    nothing to subtract, the amount stays as stored.
    """
    exact = exact_amount_if_unique(amount)
    plain = np.asarray(amount, dtype=np.float32)
    every_one_fits = _one_penny_fits(amount)
    any_deduction = False
    # Infinite inputs give the same result as an ordinary subtraction.
    with np.errstate(invalid="ignore"):
        for deduction in deductions:
            exact = exact - exact_amount_if_unique(deduction)
            plain = plain - np.asarray(deduction, dtype=np.float32)
            every_one_fits = every_one_fits & _one_penny_fits(deduction)
            any_deduction = any_deduction | (np.asarray(deduction) != 0)
    return np.where(every_one_fits & any_deduction, exact, plain)


def _one_penny_fits(stored):
    """Whether 32-bit steps next to ``stored`` are narrower than a penny."""
    return _step(stored) < 0.01


def _step(stored):
    """The gap between ``stored`` and the next 32-bit number."""
    # The step at zero is subnormal, which numpy reports as an underflow, and
    # the largest 32-bit number has no next one.
    with np.errstate(invalid="ignore", under="ignore", over="ignore"):
        step = np.spacing(np.abs(np.asarray(stored, dtype=np.float32)))
    # In 64 bits, a multiple of the smallest step doesn't underflow.
    return step.astype(np.float64)


def exact_weekly_pence(stored):
    """The pence that a stored annual amount stands for, where the rules set
    it in whole pence a week."""
    weeks = np.round(np.asarray(stored, dtype=np.float64) * 100 / WEEKS_IN_YEAR)
    return exact_pence(stored, weeks * WEEKS_IN_YEAR)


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
