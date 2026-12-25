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
    the year's 52 weeks it was paid for. The pension is the one benefit whose
    weeks can be entered (war_widows_pension_weeks)."""
    pension = person.empty_array()
    if "war_widows_pension" in benefits:
        pension = max_(person("war_widows_pension", period), 0)
    share = np.clip(person("war_widows_pension_weeks", period) / WEEKS_IN_YEAR, 0, 1)
    return min_(pension, overlapping), share


def award_after_overlap(award, overlapping, pension, share, share_paid=1):
    """A year's carer benefit after the benefits that overlap with it.

    The rule works week by week (SI 1979/597 reg. 6(1); SSI 2023/302 reg.
    16(2)). In the ``share`` of the year in which the war widow's ``pension`` was
    paid, all of ``overlapping`` comes off. In the rest, the others do. Each
    is taken to be paid at a constant rate. ``share_paid`` is the part of the
    year the award itself is for.

    Returns the award left and the share of its weeks that leave something."""
    others = share_paid * (overlapping - pension)
    weekly = np.where(share > 0, share, 1)
    with_pension = max_(award - others - share_paid * pension / weekly, 0)
    without_pension = max_(award - others, 0)
    left = share * with_pension + (1 - share) * without_pension
    weeks_left = share * (with_pension > HALF_PENNY) + (1 - share) * (
        without_pension > HALF_PENNY
    )
    return left, weeks_left
