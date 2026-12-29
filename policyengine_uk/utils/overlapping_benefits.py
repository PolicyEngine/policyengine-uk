"""The total of a list of benefits that overlap with one another."""

import numpy as np

from policyengine_uk.model_api import *

# Less than this over a year is 32-bit rounding, not a payment.
HALF_PENNY = 0.005


def underlying_incapacity_benefit(person, period):
    """Regs 12 and 16 preserve entitlement before the reg 6 adjustment."""
    paid = person("incapacity_benefit", period)
    reported = person("incapacity_benefit_reported", period)
    pension = person("war_widows_pension", period)
    return where(
        (pension > 0) & ~in_northern_ireland(person, period),
        max_(paid, reported),
        paid,
    )


def total_above_nil(person, period, benefits):
    """The benefits each person has, added up, each counted from nil up, so a
    negative input for one doesn't offset another. A list can name a family's
    or a household's benefit: each member then has the whole of it."""
    total = person.empty_array()
    for benefit in benefits:
        entity = person.entity.get_variable(benefit, check_existence=True).entity
        holder = person if entity.is_person else getattr(person, entity.key)
        amount = (
            underlying_incapacity_benefit(person, period)
            if benefit == "incapacity_benefit"
            else holder(benefit, period)
        )
        total = total + max_(amount, 0)
    return total


def in_northern_ireland(person, period):
    country = person.household("country", period)
    return country == country.possible_values.NORTHERN_IRELAND


def war_widows_pension_in(person, period, overlapping, benefits):
    """The part of ``overlapping`` that is war widow's pension, and the share of
    the year's 52 weeks it was paid for. The pension is the one benefit whose
    weeks can be entered (war_widows_pension_weeks)."""
    pension = person.empty_array()
    if "war_widows_pension" in benefits:
        pension = max_(person("war_widows_pension", period), 0)
    share = np.clip(person("war_widows_pension_weeks", period) / WEEKS_IN_YEAR, 0, 1)
    return min_(pension, overlapping), share


def carer_maternity_overlap(
    person, period, award, overlapping, pension, share, award_year, share_paid, annual
):
    """Apply regs 4 and 12 over the intersecting spells, shortest first."""
    weeks = person("maternity_allowance_weeks", period)
    maternity = min_(
        max_(0, person("maternity_allowance", period)), overlapping - pension
    )
    partial = (weeks > 0) & (weeks < WEEKS_IN_YEAR) & (maternity > 0)
    if not partial.any():
        return annual
    duration = where(award_year > 0, award_year, 1)
    fraction = where(partial, weeks / WEEKS_IN_YEAR, 1)
    base = award - share_paid * (overlapping - pension - maternity)
    pension_share = where((award_year == 1) | (share == 1), share, 0)
    pension_rate = award_year * pension / where(pension_share > 0, pension_share, 1)
    maternity_rate = maternity / fraction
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


def award_after_overlap(award, overlapping, pension, share, award_year, share_paid=1):
    """A year's carer benefit after the benefits that overlap with it.

    The rule works week by week (SI 1979/597 reg. 6(1); SSI 2023/302 reg.
    16(2)). In the ``share`` of the year in which the war widow's ``pension`` was
    paid, all of ``overlapping`` comes off. In the rest, the others do. Each
    is taken to be paid at a constant rate. For other benefits retain the
    existing annual treatment (share_paid adjusts for the taper).

    Returns the award left and the share of its weeks that leave something."""
    others = share_paid * (overlapping - pension)
    # A full-year pension overlaps every award week. Two partial periods
    # have no dates to establish coincidence. In that case, or if the
    # award duration is unknown, keep the result without this pension.
    share = np.where((award_year == 1) | (share == 1), share, 0)
    weekly = np.where(share > 0, share, 1)
    with_pension = max_(award - others - award_year * pension / weekly, 0)
    without_pension = max_(award - others, 0)
    left = share * with_pension + (1 - share) * without_pension
    weeks_left = share * (with_pension > HALF_PENNY) + (1 - share) * (
        without_pension > HALF_PENNY
    )
    return left, weeks_left
