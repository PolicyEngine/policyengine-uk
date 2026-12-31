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


class ExactPounds(np.ndarray):
    """Float64 pounds from chosen whole pennies. Never reinterpret as float32."""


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

    An amount that isn't stored exactly as a whole penny is, is a genuine
    fraction or a 32-bit sum of its own. The two can't be told apart, so it
    stays as stored.

    From £131,072 the steps are wider than a penny, so a stored amount can
    stand for two whole-penny amounts. It then stays as stored, which is
    within half a step of either. Use this for amounts that are added before a
    limit is tested, and exact_difference for amounts that are subtracted.
    """
    if isinstance(stored, ExactPounds):
        return stored
    stored = np.asarray(stored, dtype=np.float32)
    return np.where(
        _one_penny_fits(stored), exact_amount(stored), stored.astype(np.float64)
    )


def source_total(stored, calculated, size):
    """Keep a derived sum's source pennies through a float32 cache.

    Unlike a raw input, a sum above £131,072 can be disambiguated by
    its parts. Allow for rounding before cancellation of large terms.
    """
    with np.errstate(invalid="ignore", under="ignore"):
        difference = np.abs(calculated - np.asarray(stored, dtype=float))
        near = difference <= STEPS * _step(size)
    return np.where(near, calculated, exact_amount_if_unique(stored))


def exact_difference(amount, *deductions):
    """``amount`` less ``deductions``, from the whole pennies they stand for.

    Where one of them can stand for two whole-penny amounts, subtract them all
    in 32 bits as stored. Taking the pennies of the others alone would bring
    out the error in that one, which 32-bit rounding tends to absorb.
    """
    if isinstance(amount, ExactPounds):
        for deduction in deductions:
            amount = amount - deduction
        return amount
    exact = exact_amount_if_unique(amount)
    plain = np.asarray(amount, dtype=np.float32)
    every_one_fits = _one_penny_fits(amount)
    # Infinite inputs give the same result as an ordinary subtraction.
    with np.errstate(invalid="ignore"):
        for deduction in deductions:
            exact = exact - exact_amount_if_unique(deduction)
            plain = plain - np.asarray(deduction, dtype=np.float32)
            every_one_fits = every_one_fits & _one_penny_fits(deduction)
    return np.where(every_one_fits, exact, plain)


def adds_up_to(parts, minimum, as_stored):
    """Whether ``parts`` add up to at least ``minimum``, to the penny.

    They are added in 64 bits from the whole pennies they stand for. A 32-bit
    sum of pay and a large loss can be up to half a penny out, so rounding it
    would let in someone a penny short. Where a part can stand for two
    whole-penny amounts, the answer is ``as_stored``, the caller's comparison of
    the stored amounts.
    """
    total = sum(exact_amount_if_unique(part) for part in parts)
    every_one_fits = np.all([_one_penny_fits(part) for part in parts], axis=0)
    # The allowance covers only the rounding of a 64-bit sum.
    return np.where(every_one_fits, total >= minimum - 0.000_001, as_stored)


def _one_penny_fits(stored):
    """Whether 32-bit steps next to ``stored`` are narrower than a penny."""
    return _step(stored) < 0.01


def _step(stored):
    """The gap between ``stored`` and the next 32-bit number."""
    # The step at zero is subnormal, which numpy reports as an underflow, and
    # the largest 32-bit number has no next one.
    with np.errstate(invalid="ignore", under="ignore", over="ignore"):
        return np.spacing(np.abs(np.asarray(stored, dtype=np.float32)))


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
