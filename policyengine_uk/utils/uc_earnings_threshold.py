"""The earnings thresholds of Universal Credit's work-related requirements."""

import copy
import math
from fractions import Fraction

import numpy as np
from policyengine_core.model_api import (
    MONTHS_IN_YEAR,
    WEEKS_IN_YEAR,
    select,
    where,
)


def minimum_wage_in_october(period, parameters):
    """The minimum wage rates in force on 6 October, halfway through the year.

    The rates rose on 1 October until 2016, and the model's yearly rate is the
    one in force on 30 April. A reform keyed to 1 January or to January alone
    sets the yearly rate without changing October's, so each rate that such a
    reform changes is the yearly one.
    """
    year = period.start.year
    january, february, october = [
        parameters(f"{year}-{day}").gov.hmrc.minimum_wage
        for day in ("01-01", "02-01", "10-06")
    ]

    def rate(yearly, next_month, in_october):
        return yearly if yearly != next_month else in_october

    scales = [p.non_apprentice for p in (january, february, october)]
    by_age = copy.copy(scales[-1])
    if len({len(scale.amounts) for scale in scales}) == 1:
        by_age.thresholds = list(map(rate, *(s.thresholds for s in scales)))
        by_age.amounts = list(map(rate, *(s.amounts for s in scales)))
    return by_age, rate(january.apprentice, february.apprentice, october.apprentice)


def is_ineligible_partner(person, period):
    """A member of the couple who cannot be a joint claimant (reg. 3(3))."""
    return person("is_uc_assessed_claimant", period) & person(
        "uc_is_ineligible_partner", period
    )


def threshold_hours(person, period, parameters):
    """The weekly hours in a person's individual threshold (reg. 90(2)), or
    those a partner who is not a joint claimant adds to the couple's."""
    p = parameters(period).gov.dwp.universal_credit
    work = p.work_requirements
    floor = p.means_test.minimum_income_floor
    group = person("uc_work_related_group_apart_from_earnings", period)
    groups = group.possible_values
    return select(
        [
            # Reg. 90(3)(b)(ii): a partner who is not a joint claimant adds
            # "the amount a person would be paid for 35 hours per week" to the
            # couple threshold.
            is_ineligible_partner(person, period),
            # Reg. 90(2)(b): "the expected number of hours per week in the
            # case of a claimant who would otherwise fall within section 22".
            group == groups.ALL_REQUIREMENTS,
            # Reg. 90(2)(a): "16 hours per week, in the case of a claimant who
            # would otherwise fall within section 20 ... or section 21".
            (group == groups.INTERVIEW_ONLY) | (group == groups.WORK_PREPARATION),
            # Reg. 90(2) sets no threshold for a claimant in section 19 for a
            # reason other than earnings; the parameter holds the hours the
            # model uses for such a partner (none).
            group == groups.NO_REQUIREMENTS,
        ],
        [
            floor.ineligible_partner_hours,
            person("uc_expected_hours", period),
            work.interview_or_preparation_threshold_hours,
            floor.no_requirements_partner_hours,
        ],
        default=0,
    )


def threshold_hourly_rate(person, period, wage):
    """The hourly rate in a person's threshold, from a minimum wage scale.

    Reg. 90(2) uses the rate "a person of the same age as the claimant would
    be paid" under NMW Regs reg. 4 or 4A(1)(a) to (c): the rate for their age,
    never the apprenticeship rate of reg. 4A(1)(d). Reg. 90(3)(b)(ii) uses
    "the hourly rate specified in regulation 4", the national living wage
    rate, whatever the partner's age: the scale's top rate (the adult rate
    before 1 April 2016).
    """
    return where(
        is_ineligible_partner(person, period),
        wage.calc(np.full(person.count, 200.0)),
        wage.calc(person("age", period)),
    )


def as_entered(number):
    """The decimal that a stored number stands for, as an exact fraction.

    A stored number is seldom exactly the decimal that was entered: 16.3 hours
    is stored as 16.299999. The shortest decimal stored as that same 32-bit
    number is the one entered, up to seven figures.
    """
    return Fraction(str(np.float32(number)))


def year_at_weekly_threshold(weekly, year):
    """The year's pay, in pence, that just reaches a weekly amount.

    ``weekly`` is an exact fraction, in pounds. Regs. 90 and 99(6) turn it into
    a monthly amount, multiplying by 52 and dividing by 12, and reg. 6(1A) then
    disregards any fraction of a pound. Both rules date from November 2015
    (SI 2015/1754 regs. 2 and 4). Before that the regulations compared weekly
    earnings with the weekly amount, to the nearest penny (reg. 6(1)), so
    2015-16, read on 6 October 2015, does too.
    """
    if year < 2016:
        return math.floor(weekly * 100 + Fraction(1, 2)) * WEEKS_IN_YEAR
    return math.floor(weekly * WEEKS_IN_YEAR / MONTHS_IN_YEAR) * MONTHS_IN_YEAR * 100


def year_at_hours_threshold(hourly_rate, hours, year):
    """The year's pay, in pence, that just reaches each person's threshold of
    a number of weekly hours at an hourly rate."""
    pairs = np.stack(np.broadcast_arrays(hourly_rate, hours), axis=1)
    # Few pairs differ, so each is worked out once, in exact fractions.
    kinds, kind = np.unique(pairs.astype(np.float32), axis=0, return_inverse=True)
    thresholds = [
        year_at_weekly_threshold(as_entered(rate) * as_entered(weekly_hours), year)
        for rate, weekly_hours in kinds
    ]
    return np.array(thresholds, dtype=np.float64)[kind.reshape(-1)]
