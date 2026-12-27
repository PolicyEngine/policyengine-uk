"""Firm-level statutory family pay from weeks and average earnings.

The six family payments (maternity, adoption, paternity, shared parental,
parental bereavement and neonatal care pay) are worked out the same way from
a prescribed rate and an earnings-related rate, so their formulas share these.
Maternity pay takes ``family.prescribed_rate`` and the other five
``family.prescribed_rate_other``, whose 2026 change is a day later.
"""

import numpy as np
from policyengine_core.model_api import max_, min_

# The model's parameters start in 2015-16, so a formula that needs the
# previous year's rules cannot be calculated for 2015.
FIRST_PARAMETER_YEAR = 2015


def previous_year_has_parameters(period):
    """Whether the parameters reach back to the year before ``period``."""
    return period.last_year.start.year >= FIRST_PARAMETER_YEAR


def require_earnings(weeks, earnings, weeks_name, earnings_name, applies=True):
    """Raise where weeks are above 0 but the normal weekly earnings the pay
    is worked out from are 0 or less, which the law never gives: the pay
    would be 0. ``applies`` limits the check to where the formula reads the
    earnings. It looks at values, so an omitted input, a default and an
    explicit 0 are treated alike."""
    missing = (
        (np.asarray(applies, dtype=float) > 0)
        & (np.asarray(weeks) > 0)
        & (np.asarray(earnings) <= 0)
    )
    count = int(np.sum(missing))
    if count:
        raise ValueError(
            f"{weeks_name} is above 0 for {count} firms whose {earnings_name} "
            "is 0 or less. Supply the group's average normal weekly earnings; the "
            "firm's paybill divided by its employees and by 52 is a proxy."
        )


def earnings_related_rate(family, normal_weekly_earnings):
    """The earnings-related weekly rate: the share in ``family.earnings_rate``
    of the average normal weekly earnings, with negative earnings as 0.
    ``family`` is ``gov.hmrc.statutory_payments.family`` at an instant."""
    return family.earnings_rate * max_(normal_weekly_earnings, 0)


def lower_rate_pay(family, prescribed_rate, weeks, normal_weekly_earnings):
    """Pay for ``weeks`` at the lower of ``prescribed_rate`` and the
    earnings-related rate, applied to the group's average earnings. Negative
    weeks count as 0."""
    rate = min_(
        prescribed_rate,
        earnings_related_rate(family, normal_weekly_earnings),
    )
    return max_(weeks, 0) * rate


def two_phase_pay(
    family,
    prescribed_rate,
    weeks_at_earnings_related_rate,
    weeks_at_prescribed_rate,
    normal_weekly_earnings,
):
    """Maternity or adoption pay: weeks at the earnings-related rate alone,
    plus weeks at the lower of ``prescribed_rate`` and the earnings-related rate.
    Negative weeks count as 0."""
    earnings_related = max_(weeks_at_earnings_related_rate, 0) * earnings_related_rate(
        family, normal_weekly_earnings
    )
    return earnings_related + lower_rate_pay(
        family, prescribed_rate, weeks_at_prescribed_rate, normal_weekly_earnings
    )
