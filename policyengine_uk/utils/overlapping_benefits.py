"""The total of a list of benefits that overlap with one another."""

import numpy as np

from policyengine_uk.model_api import *

# Less than this over a year is 32-bit rounding, not a payment.
HALF_PENNY = 0.005


def total_above_nil(person, period, benefits):
    """The benefits each person has, added up, each counted from nil up, so a
    negative input for one doesn't offset another. A list can name a family's
    or a household's benefit: each member then has the whole of it."""
    total = person.empty_array()
    for benefit in benefits:
        entity = person.entity.get_variable(benefit, check_existence=True).entity
        holder = person if entity.is_person else getattr(person, entity.key)
        total = total + max_(holder(benefit, period), 0)
    return total


def in_northern_ireland(person, period):
    country = person.household("country", period)
    return country == country.possible_values.NORTHERN_IRELAND


def war_widows_pension_in(person, period, overlapping, benefits):
    """The part of ``overlapping`` that is war widow's pension, and the share of
    the year's 52 weeks it was paid for (war_widows_pension_weeks)."""
    pension = person.empty_array()
    if "war_widows_pension" in benefits:
        pension = max_(person("war_widows_pension", period), 0)
    share = np.clip(person("war_widows_pension_weeks", period) / WEEKS_IN_YEAR, 0, 1)
    return min_(pension, overlapping), share


def carer_award_duration(award, rate, award_year, tapered):
    """The share of the year a carer award covers. Zero means unknown.

    A projected rate isn't rounded as the published one is, so weeks at up to
    5p from it count. No award covers more than a year. A tapered award can be
    a full year at less than the rate, so only a full year is inferred."""
    weeks = np.rint(award / np.where(rate > 0, rate, 1))
    weekly = award / np.where(weeks > 0, weeks, 1)
    near = np.where(
        (weeks > 0) & (weeks <= WEEKS_IN_YEAR) & (np.abs(weekly - rate) < 0.05),
        weeks / WEEKS_IN_YEAR,
        0,
    )
    near = np.where((rate > 0) & (award >= rate * WEEKS_IN_YEAR), 1, near)
    if tapered:
        near = np.where(near == 1, 1, 0)
    return np.where(award_year > 0, award_year, near)


def carer_maternity_overlap(
    person, period, award, overlapping, pension, share, duration, share_paid, annual
):
    """Apply regs 4 and 12 over the intersecting spells, shortest first.

    Amounts are totals over the weeks of the award (``duration``). Where those
    are unknown, the ``annual`` comparison stays."""
    weeks = person("maternity_allowance_weeks", period)
    maternity = min_(
        max_(0, person("maternity_allowance", period)), overlapping - pension
    )
    partial = (weeks > 0) & (weeks < WEEKS_IN_YEAR) & (maternity > 0) & (duration > 0)
    if not partial.any():
        return annual
    duration = where(duration > 0, duration, 1)
    fraction = where(partial, weeks / WEEKS_IN_YEAR, 1)
    base = award - share_paid * (overlapping - pension - maternity)
    # The dated MA calculation already aligns the ends of the spells.
    # Use the original pension duration for its rate, then intersect it
    # with the award just as for MA.
    pension_rate = duration * pension / where(share > 0, share, 1)
    pension_share = where(
        (duration < 1) & (share < 1),
        where(pension > 0, min_(1, share / duration), 0),
        share,
    ).astype(share.dtype)
    maternity_rate = duration * maternity / fraction
    fraction = min_(1, fraction / duration)
    both = min_(pension_share, fraction)
    left = (
        both * max_(0, base - pension_rate - maternity_rate)
        + (fraction - both) * max_(0, base - maternity_rate)
        + (pension_share - both) * max_(0, base - pension_rate)
        + (1 - max_(fraction, pension_share)) * max_(0, base)
    )
    return where(partial, left, annual)


def award_share(award, rate):
    """Infer whole weeks at the standard rate. Zero also denotes unknown duration."""
    weeks = np.rint(award / np.where(rate > 0, rate, 1))
    known = (
        (rate > 0)
        & (weeks > 0)
        & (weeks <= WEEKS_IN_YEAR)
        & (np.abs(award - weeks * rate) < HALF_PENNY)
    )
    return np.where(known, weeks / WEEKS_IN_YEAR, 0)


def carer_support_payable_weeks(
    person, period, parameters, gross, paid, overlap, fallback
):
    """Count weeks when MA and the paid balance identify the deduction.

    SSI 2023/302 regs 14A, 14B and 16. A separate ESA spell at the
    main rate takes whole weeks. Require the full deduction for both
    spells before treating them as separate. Other combinations can
    exhaust a week together, so retain the caller's estimate for those.
    """
    weeks = person("maternity_allowance_weeks", period)
    valid = (weeks > 0) & (weeks <= WEEKS_IN_YEAR) & (paid > 0)
    if period.start.year < 2026 or not valid.any():
        return fallback
    csp = parameters(period).gov.social_security_scotland.carer_support_payment
    rate = csp.rate
    if rate <= 0 or "maternity_allowance" not in csp.overlapping_benefits:
        return fallback
    award = np.rint(gross / rate)
    ma = person("maternity_allowance", period)
    below = ma < weeks.astype(float) * rate - HALF_PENNY
    esa = max_(0, person("esa_contrib", period))
    esa_rate = parameters(period).gov.dwp.ESA.contrib.main_rate
    cancelled = np.rint(esa / max(esa_rate, 0.01))
    separate = (
        (award == WEEKS_IN_YEAR)
        & (esa_rate >= rate)
        & (abs(esa - cancelled * esa_rate) < HALF_PENNY)
        & (weeks + cancelled <= award)
        & (abs(gross - paid - ma - cancelled * rate) < HALF_PENNY)
    )
    # MA alone may start outside the award. Below the weekly rate
    # every award week survives, even for a whole multiple of paid CSP.
    lost = np.rint((gross - paid) / rate)
    whole = (
        (abs(gross - paid - lost * rate) < HALF_PENNY)
        & (lost <= weeks)
        & (lost >= award + weeks - WEEKS_IN_YEAR)
    )
    alone = (
        (esa == 0)
        & (paid <= gross)
        & (gross - paid <= ma + HALF_PENNY)
        & (below | whole)
    )
    known = (
        valid
        & (award_share(gross, rate) > 0)
        & (ma > 0)
        & (abs(overlap - ma - esa) < HALF_PENNY)
        & (alone | (below & separate))
    )
    return where(known, award - where(below, cancelled, lost), fallback)


def award_after_overlap(award, overlapping, pension, share, award_year, share_paid=1):
    """A year's carer benefit after the benefits that overlap with it.

    The rule works week by week (SI 1979/597 reg. 6(1); SSI 2023/302 reg.
    16(2)). In the ``share`` of the year in which the war widow's ``pension`` was
    paid, all of ``overlapping`` comes off. In the rest, the others do. Each
    is taken to be paid at a constant rate. For other benefits retain the
    existing annual treatment (share_paid adjusts for the taper).

    Returns the award left and the share of its weeks that leave something."""
    others = share_paid * (overlapping - pension)
    # Keep the undated fallback only up to the number of weeks that
    # can fit outside the pension. A 51-week award and 51-week pension
    # must coincide for at least 50 weeks in the model's 52-week year.
    weekly = np.where(share > 0, share, 1)
    partial = (award_year > 0) & (award_year < 1) & (share < 1) & (pension > 0)
    # award_year may be float64. Keep the pension share's precision
    # so unrelated households retain their exact supplement amounts.
    minimum = np.maximum(0, award_year + share - 1)
    fraction = minimum / np.where(award_year > 0, award_year, 1)
    share = np.where(
        partial,
        fraction.astype(share.dtype),
        np.where((award_year == 1) | (share == 1), share, 0),
    )
    with_pension = max_(award - others - award_year * pension / weekly, 0)
    without_pension = max_(award - others, 0)
    left = share * with_pension + (1 - share) * without_pension
    weeks_left = share * (with_pension > HALF_PENNY) + (1 - share) * (
        without_pension > HALF_PENNY
    )
    return left, weeks_left
