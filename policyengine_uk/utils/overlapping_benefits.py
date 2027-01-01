"""The total of a list of benefits that overlap with one another."""

import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.jsa_contrib_calculated import (
    assessed_payable_weeks,
)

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
    """Apply regs 4 and 12 over the intersecting spells.

    The entries hold no dates, so the award, the pension and the Maternity
    Allowance are taken to end together. Amounts are totals over the weeks of
    the award (``duration``). Where those are unknown, the ``annual``
    comparison stays."""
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
    pension_rate = duration * pension / where(share > 0, share, 1)
    pension_share = min_(1, share / duration)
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


def maternity_payable_weeks(
    person, period, csp, parameters, gross, paid, overlap, award_year, fallback
):
    """Count weeks when MA and the paid balance identify the deduction.

    SSI 2023/302 regs 14A, 14B and 16. A separate ESA spell at the
    main rate takes whole weeks. Require the full deduction for both
    spells before treating them as separate. Other combinations can
    exhaust a week together, so retain the caller's estimate for those.
    """
    if (
        period.start.year < 2026
        or "maternity_allowance" not in csp.overlapping_benefits
    ):
        return fallback
    weeks = person("maternity_allowance_weeks", period)
    valid = (weeks > 0) & (weeks <= WEEKS_IN_YEAR) & (paid > 0) & (award_year > 0)
    if not valid.any():
        return fallback
    rate = csp.rate
    award = np.rint(gross / rate)
    ma = person("maternity_allowance", period)
    esa = max_(0, person("esa_contrib", period))
    deducted = gross - paid
    lost = np.rint(deducted / rate)
    whole_weeks = abs(deducted - lost * rate) < HALF_PENNY
    # An average rate can hide a higher one that cancelled whole weeks.
    # A deduction in whole carer weeks must also fit weeks at the average.
    average = ma / np.where(weeks > 0, weeks, 1)
    at_average = (
        abs(deducted - np.rint(deducted / max_(average, 0.01)) * average) < HALF_PENNY
    )
    below = (ma < weeks.astype(float) * rate - HALF_PENNY) & (
        (esa > 0) | ~whole_weeks | at_average
    )
    esa_rate = parameters(period).gov.dwp.ESA.contrib.main_rate if parameters else 0
    cancelled = np.rint(esa / max(esa_rate, 0.01))
    separate = (
        (award == WEEKS_IN_YEAR)
        & (esa_rate >= rate)
        & (abs(esa - cancelled * esa_rate) < HALF_PENNY)
        & (weeks + cancelled <= award)
        & (abs(gross - paid - ma - cancelled * rate) < HALF_PENNY)
    )
    # MA alone may start outside the award. At a constant rate below the
    # weekly one every award week survives.
    whole = whole_weeks & (lost <= weeks) & (lost >= award + weeks - WEEKS_IN_YEAR)
    alone = (
        (esa == 0)
        & (paid <= gross)
        & (gross - paid <= ma + HALF_PENNY)
        & (below | whole)
    )
    known = (
        valid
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
    # Another overlapping benefit comes off for the whole year, more than a
    # part-year award owes, so the pension is then left out as before.
    weekly = np.where(share > 0, share, 1)
    partial = (
        (award_year > 0)
        & (award_year < 1)
        & (share < 1)
        & (pension > 0)
        & (others < HALF_PENNY)
    )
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


def _jsa_start_for_payable_weeks(
    start, weeks, target, active, spells, weekly, maternity_weeks, length
):
    """Find the nearest feasible start or retain the annual comparison."""
    rows = active & (target >= 0) & (target <= length)
    if not rows.any():
        return start, active

    # Each column is a possible start counted back from year end. Only
    # weeks with a positive balance that JSA extinguishes can change count.
    starts = np.arange(WEEKS_IN_YEAR + 1)
    ends = starts + weeks[rows, None]
    payable = np.zeros_like(ends)
    for low, stop, balance in spells:
        low = np.broadcast_to(low, start.shape)[rows, None]
        stop = stop[rows, None]
        positive = balance[rows, None] * WEEKS_IN_YEAR > HALF_PENNY
        cancelled = (balance - weekly)[rows, None] * WEEKS_IN_YEAR <= HALF_PENNY
        shared = np.maximum(0, np.minimum(stop, ends) - np.maximum(low, starts))
        # Durations are whole weeks stored as fractions of a year.
        payable += np.rint(
            positive * (np.maximum(0, stop - low) - cancelled * shared)
        ).astype(int)

    matches = (
        (starts >= maternity_weeks[rows, None])
        & (ends <= WEEKS_IN_YEAR)
        & (payable == target[rows, None])
    )
    distance = np.abs(starts - start[rows, None])
    nearest = np.argmin(np.where(matches, distance, np.inf), axis=1)
    result = start.copy()
    result[rows] = nearest
    eligible = active.copy()
    eligible[rows] = matches.any(axis=1)
    return result, eligible


def assessed_jsa_overlap(
    person,
    period,
    parameters,
    benefits,
    gross,
    overlap,
    pension,
    share,
    duration,
    *,
    share_paid=1,
    support_weeks=None,
):
    """Return the award and positive weeks where assessed JSA gives a spell.

    Count back from year end, starting JSA at zero, or just beyond the
    weeks of Maternity Allowance. A pension paid all year moves nothing. One
    paid for part of the year can lie on either side of the JSA weeks, so
    it needs an entered number of payable weeks.
    JSA cannot share maternity weeks (JSA Regulations 1996 reg 15).
    Keep the prior comparison if the entries cannot be placed.
    """
    if parameters is None or period.start.year < 2025 or "jsa_contrib" not in benefits:
        return None
    assessed = person("jsa_contrib_use_assessed_award", period)
    if not assessed.any():
        return None
    jsa = person("jsa_contrib", period)
    active = (
        assessed & (jsa > 0) & (duration > 0) & ~in_northern_ireland(person, period)
    )
    if not active.any() or is_supplied_input(person, "jsa_contrib", period, jsa):
        return None
    calculated = person("jsa_contrib_calculated", period)
    if is_supplied_input(person, "jsa_contrib_calculated", period, calculated):
        return None
    p = parameters(period).gov.dwp.JSA.contrib
    weeks = assessed_payable_weeks(person, period, p)
    active &= (weeks > 0) & (jsa == calculated) & (overlap >= jsa)
    # The assessment pays a constant penny rate in every complete week.
    weekly = np.round(jsa.astype(float) / np.maximum(1, weeks), 2)
    length = duration * WEEKS_IN_YEAR
    war = where(pension > 0, share * WEEKS_IN_YEAR, 0)
    maternity = 0
    ma = np.zeros_like(weeks)
    if "maternity_allowance" in benefits:
        count = person("maternity_allowance_weeks", period)
        amount = max_(0, person("maternity_allowance", period))
        maternity = where((count > 0) & (count < WEEKS_IN_YEAR), amount, 0)
        ma = where(maternity > 0, count, 0)
    steady = share_paid * (overlap - jsa - pension - maternity)
    # Undated income cannot be spread across JSA weeks. In particular,
    # ESA and JSA are separate (Welfare Reform Act 2007 s1(3)).
    active &= (overlap - jsa - pension - maternity <= HALF_PENNY) & (
        ma + weeks <= WEEKS_IN_YEAR
    )
    # Retain the existing pension rule for two undated partial awards.
    dropped = (war > 0) & (duration < 1) & (share < 1) & (ma == 0)
    war = where(dropped, 0, war)
    timed = (war > 0) & (share < 1)
    if support_weeks is None:
        active &= ~timed
    else:
        active &= ~timed | ((support_weeks >= 0) & (support_weeks <= length))
    rate = (gross.astype(float) - steady) / where(length > 0, length, 1)
    war_rate = pension / np.maximum(1, war)
    ma_rate = maternity / np.maximum(1, ma)
    # Count back from year end. Both existing timed spells end there.
    end = max_(where(timed, war, 0), ma)
    start = max_(0, min_(end, WEEKS_IN_YEAR - weeks))
    boundaries = [0, min_(war, ma), end, WEEKS_IN_YEAR]
    spells = []
    for low, high in zip(boundaries, boundaries[1:]):
        stop = min_(length, high)
        balance = rate - (war > low) * war_rate - (ma > low) * ma_rate
        spells.append((low, stop, balance))
    if support_weeks is not None:
        start, active = _jsa_start_for_payable_weeks(
            start, weeks, support_weeks, active, spells, weekly, ma, length
        )
    paid = payable = 0
    for low, stop, balance in spells:
        span = max_(0, stop - low)
        shared = max_(0, min_(stop, start + weeks) - max_(low, start))
        for count, net in ((span - shared, balance), (shared, balance - weekly)):
            positive = net * WEEKS_IN_YEAR > HALF_PENNY
            paid += count * where(positive, net, 0)
            payable += count * positive
    # A pension left out of the comparison must fit outside payable weeks.
    active &= ~dropped | (share * WEEKS_IN_YEAR + payable <= WEEKS_IN_YEAR)
    return active, paid, payable


def carer_support_payable_weeks(
    person, period, csp, *, additional=False, parameters=None
):
    """Weeks payable under SSI 2023/302 regs 14A, 14B and 16.

    A reported payment in whole unreduced weeks can reveal weeks cancelled
    by overlap. Annual netting alone cannot. Keep each component's previous
    estimate when the same amounts could describe a steady reduction.
    """
    paid = person("carer_support_payment", period)
    gross = person("carer_support_payment_pre_overlap", period)
    overlap = person("carer_support_payment_overlapping_benefits", period)
    rate = csp.rate
    safe_rate = where(rate > 0, rate, 1)
    full = np.asarray(rate * WEEKS_IN_YEAR, dtype=gross.dtype)
    shared = gross - overlap * gross / where(full > 0, full, 1)
    state_pension = person("carer_support_payment_overlapping_state_pension", period)
    war_pension, war_share = war_widows_pension_in(
        person, period, overlap, csp.overlapping_benefits
    )
    award_year = award_share(gross, rate)
    left, weeks_left = award_after_overlap(
        gross, overlap, war_pension, war_share, award_year
    )
    if additional:
        # Recover pennies before subtraction, especially near full overlap.
        # Compare annual amounts before division: £4,495.40 / 52 can
        # round just below £86.45 and turn one reported week into 52.
        annual_rate = np.round(rate * WEEKS_IN_YEAR, 2)
        annual_net = annual_rate - np.round(overlap.astype(float), 2)
        net_rate = annual_net / WEEKS_IN_YEAR
        # Allow £1 for rounding when checking whether constant overlap fits.
        # Compare in the stored payment dtype so an exact £1 excess fits.
        limit = np.asarray(annual_net + 1, dtype=paid.dtype)
        # A war widow's pension paid all year is as steady as State Pension.
        pension = state_pension + where(war_share == 1, war_pension, 0)
        # Compare annual amounts because £2,247.70 / 52 rounds below £43.225.
        # ESA and JSA stop payment in their weeks, and Maternity Allowance lasts at most 39 weeks.
        steady = (overlap <= pension) | (annual_net >= annual_rate / 2)
        constant = steady & (net_rate > 0) & (paid <= limit)
        estimated = paid / where(constant, net_rate, safe_rate)
        full_award = steady & (gross == full) & (paid == gross - overlap)
        # ESA at the rate from age 25 stops payment in its weeks, and so does a
        # full State Pension. Then the paid amount shows how many weeks are left
        # of a part-year award. A pension that is steady all year takes the
        # award's share of the year from it, and a pension that is paid only
        # within the award takes all of its amount. Allow £1 for rounding.
        pension_fits = (abs(paid - shared) <= 1) | (abs(paid - (gross - overlap)) <= 1)
        # Any other benefit that takes at most half of the award leaves at
        # least half of its weeks.
        other_fits = (paid <= shared + 1) & (overlap <= gross / 2)
        whole_award = where(overlap <= pension, pension_fits, other_fits)
        part_year = where(whole_award, gross, min_(paid, gross)) / safe_rate
        estimated = where(
            (gross > 0) & (gross < full),
            part_year,
            where(full_award, WEEKS_IN_YEAR, estimated),
        )
        war_weeks_known = (
            (war_pension > 0)
            & (gross > 0)
            & (overlap <= state_pension + war_pension)
            & (abs(paid - left) <= 1)
        )
        estimated = where(war_weeks_known, gross / safe_rate * weeks_left, estimated)
    else:
        amount = max_(gross, paid)
        estimated = amount / where(full > 0, full, 1) * WEEKS_IN_YEAR
        # Known pension weeks also apply to a matching reported payment.
        matches = (war_pension > 0) & (abs(paid - left) < HALF_PENNY)
        estimated = estimated * where(matches, weeks_left, 1)

    # A deduction smaller than the overlapping benefit means some of it
    # could not be deducted. Exclude a steady benefit prorated to the award.
    # Compare to half a penny: even £86.46 against £86.45 cancels a week.
    paid_year = award_share(paid, rate)
    cancelled = (
        (award_year > paid_year)
        & (paid_year > 0)
        & (paid - (gross - overlap) > HALF_PENNY)
        & (abs(paid - shared) > HALF_PENNY)
        # A pension alongside another benefit can reduce the rate in
        # the remaining weeks. Whole multiples then give no duration.
        & ((state_pension <= 0) | (overlap <= state_pension))
        & (war_pension == 0)
    )
    estimated = where(cancelled, paid / safe_rate, estimated)
    estimated = maternity_payable_weeks(
        person, period, csp, parameters, gross, paid, overlap, award_year, estimated
    )
    assessed = assessed_jsa_overlap(
        person,
        period,
        parameters,
        csp.overlapping_benefits,
        gross,
        overlap,
        war_pension,
        war_share,
        award_year,
    )
    if assessed is not None and not is_supplied_input(
        person, "carer_support_payment", period, paid
    ):
        active, amount, payable = assessed
        estimated = where(
            active & (abs(paid - amount) < HALF_PENNY), payable, estimated
        )
    # Both supplements use the entered count directly and the resulting
    # CSP payment below. Only rows without a count need the JSA estimate.
    supplied = person("carer_support_payment_weeks", period)
    if additional:
        care = person("carer_additional_person_weeks", period)
        supplied = where(care >= 0, care, supplied)
    weeks = min_(where(supplied >= 0, supplied, estimated), WEEKS_IN_YEAR)
    return where((paid > 0) & (rate > 0), weeks, 0)
