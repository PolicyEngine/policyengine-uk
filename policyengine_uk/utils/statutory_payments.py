"""Firm-level statutory family pay from weeks and average earnings.

The six family payments (maternity, adoption, paternity, shared parental,
parental bereavement and neonatal care pay) share one prescribed rate and one
earnings-related rate, so their formulas share these.
"""

from policyengine_core.model_api import max_, min_


def earnings_related_rate(family, normal_weekly_earnings):
    """The earnings-related weekly rate: the share in ``family.earnings_rate``
    of the average normal weekly earnings, with negative earnings as 0.
    ``family`` is ``gov.hmrc.statutory_payments.family`` at an instant."""
    return family.earnings_rate * max_(normal_weekly_earnings, 0)


def lower_rate_pay(family, weeks, normal_weekly_earnings):
    """Pay for ``weeks`` at the lower of the prescribed rate and the
    earnings-related rate, applied to the group's average earnings. Negative
    weeks count as 0."""
    rate = min_(
        family.prescribed_rate,
        earnings_related_rate(family, normal_weekly_earnings),
    )
    return max_(weeks, 0) * rate


def two_phase_pay(
    family,
    weeks_at_earnings_related_rate,
    weeks_at_prescribed_rate,
    normal_weekly_earnings,
):
    """Maternity or adoption pay: weeks at the earnings-related rate alone,
    plus weeks at the lower of the prescribed and earnings-related rates.
    Negative weeks count as 0."""
    earnings_related = max_(weeks_at_earnings_related_rate, 0) * earnings_related_rate(
        family, normal_weekly_earnings
    )
    return earnings_related + lower_rate_pay(
        family, weeks_at_prescribed_rate, normal_weekly_earnings
    )
