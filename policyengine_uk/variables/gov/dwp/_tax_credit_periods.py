"""Relevant periods for tax credits (SI 2002/2008 regs 7 and 8)."""

from datetime import date

import numpy as np

from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)
from policyengine_uk.utils.dates import birth_day
from policyengine_uk.utils.reform_roles import entered
from policyengine_uk.utils.supplied_inputs import supplied_rows
from policyengine_uk.variables.gov.dwp.CTC_maximum_rate import CTC_maximum_rate
from policyengine_uk.variables.gov.dwp.WTC_maximum_rate import WTC_maximum_rate
from policyengine_uk.variables.gov.dwp._tax_credit_rates import days_in_tax_year


def september_year(birth, age):
    return birth // 10000 + age + (birth % 10000 >= 901)


def august_days(period):
    year = period.start.year
    return (date(year, 9, 1) - date(year, 4, 6)).days


def childcare_days(period):
    # SI 2002/2005 reg 2: a week begins on Sunday.
    september = date(period.start.year, 9, 1)
    return august_days(period) + 1 + (5 - september.weekday()) % 7


def week_starts(period, days):
    """The Sunday on or before each day, or 6 April if later.

    Days outside the year stay: their week belongs to the next award."""
    weekday = date(period.start.year, 4, 6).isoweekday()
    sundays = np.maximum(0, days - (days + weekday) % 7)
    return np.where(days < days_in_tax_year(period), sundays, days)


def childcare_end_year(person, period, parameters):
    p = parameters(
        period
    ).gov.dwp.tax_credits.working_tax_credit.childcare_child_age_limit
    # Reg 14(4) lists PIP but not ADP. CDP counts only from 6 April 2020.
    # Zero payments alone can be defaults. A completed PIP assessment
    # distinguishes no award from no information (-1 for unassessed),
    # unless a hospital stay stopped the award (reg 14(4)(a) and (d)).
    assessed = (person("pip_dl_points", period) >= 0) & (
        person("pip_m_points", period) >= 0
    )
    if assessed.any():
        stopped = person("disability_benefit_stopped_by_hospital_stay", period)
        kinds = stopped.possible_values
        assessed &= ~(
            person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
            | (
                person(
                    "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
                    period,
                )
                & (
                    (stopped == kinds.PERSONAL_INDEPENDENCE_PAYMENT)
                    | (stopped == kinds.NOT_STATED)
                )
            )
        )
    evidence = (
        assessed
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )
    disabled = person("is_blind", period) | (
        person("is_disabled_for_benefits", period) & ~evidence
    )
    for benefit in p.disabled_child_benefits:
        disabled |= person(benefit, period) > 0
    # The parameters give the first excluded age, one above the birthday.
    return september_year(
        birth_day(person, period), np.where(disabled, p.disabled, p.standard) - 1
    )


def annual_assessment(person, period):
    """An entered assessment gives no breakdown across a birth."""
    units = person.simulation.populations["benunit"]
    annual = np.zeros(units.count, dtype=bool)
    for name in (
        "WTC_maximum_rate",
        "CTC_maximum_rate",
        *WTC_maximum_rate.adds,
        *CTC_maximum_rate.adds,
    ):
        annual |= supplied_rows(units, name, period)
    for name in (
        "is_CTC_child_limit_exception",
        "is_CTC_child_element_included",
        "is_CTC_child_limit_own_exception",
        "is_CTC_child_limit_exempt",
        "ctc_child_limit_position",
    ):
        annual |= units.any(supplied_rows(person, name, period))
    return units.project(annual)


def birth_offsets(person, period, parameters):
    """First possible day of responsibility, zero for unobserved birthdays."""
    year = period.start.year
    offsets = np.zeros(person.count, dtype=np.int64)
    if year < 2015 or not parameters(period).gov.dwp.tax_credits.active:
        return offsets
    observed = np.zeros(person.count, dtype=bool)
    if entered(person, "date_of_birth", period):
        observed |= person("date_of_birth", period) > 0
    if entered(person, "months_since_last_birthday", period):
        months = person("months_since_last_birthday", period)
        observed |= (months != 6) & (months > 0)
    if not observed.any():
        return offsets
    dates = birth_day(person, period)[observed].astype(np.int64)
    months = ((dates // 10000 - 1970) * 12 + dates // 100 % 100 - 1).astype(
        "datetime64[M]"
    )
    fiscal_start = np.datetime64(f"{year}-04-06")
    elapsed = (months.astype("datetime64[D]") - fiscal_start).astype(int)
    offsets[observed] = np.clip(elapsed + dates % 100 - 1, 0, days_in_tax_year(period))
    if offsets.any():
        offsets[annual_assessment(person, period)] = 0
    return offsets


def child_ends(person, period, parameters):
    """Days of responsibility, retaining the annual education and extension inputs."""
    child = person("is_child_or_qualifying_young_person_for_child_tax_credit", period)
    days = days_in_tax_year(period)
    if period.start.year < 2015 or not parameters(period).gov.dwp.tax_credits.active:
        return child * days
    birth = birth_day(person, period)
    p = parameters(period).gov.dwp.tax_credits.child_tax_credit.eligibility
    ends = september_year(birth, p.child_age_limit) == period.start.year
    continuing = person(
        "meets_qualifying_young_person_education_or_training_condition_for_child_tax_credit",
        period,
    ) & person(
        "meets_qualifying_young_person_entry_condition_for_child_tax_credit", period
    )
    extension = (
        person("is_in_child_tax_credit_extension_period", period)
        & ~person("is_in_remunerative_work_for_child_tax_credit", period)
        & (person("current_education", period) == EducationType.NOT_IN_EDUCATION)
        & ~person("is_in_approved_training", period)
    )
    # SI 2002/2007 reg 4(1A),(2A): on a 31 August birthday the
    # first condition already applies that day.
    last = august_days(period) - (birth % 10000 == 831)
    return child * np.where(ends & ~continuing & ~extension, last, days)


def child_days(person, period, parameters):
    return np.maximum(
        0,
        child_ends(person, period, parameters)
        - birth_offsets(person, period, parameters),
    )


def parent_days(benunit, period, parameters, qualifying=None):
    days = days_in_tax_year(period)
    ends = child_ends(benunit.members, period, parameters)
    starts = birth_offsets(benunit.members, period, parameters)
    if qualifying is not None:
        ends = ends * qualifying
    # Existing children cover a prefix, newborns a suffix. Count overlap once.
    prefix = benunit.max(ends * (starts == 0))
    suffix = benunit.max(np.where(starts > 0, np.maximum(0, ends - starts), 0))
    covered = np.minimum(days, prefix + suffix)
    if qualifying is not None:
        return covered
    return np.where(benunit.any(ends > 0), covered, days)


def worker_days(benunit, period, parameters):
    """Reg 4 routes that survive the last dependent child leaving.

    They hold from the start of the year or not at all: a worker who turns 60
    after 6 October needs a second claim (Tax Credits Act 2002 ss 3 and 5), and the
    model has no entry for one."""
    days = days_in_tax_year(period)
    parent = parent_days(benunit, period, parameters)
    if np.all(parent == days):
        return parent
    p = parameters(period).gov.dwp.tax_credits.working_tax_credit
    person = benunit.members
    age = person("age", period)
    hours = person("weekly_hours", period)
    independent = benunit.any(
        person("is_claimant_or_partner", period)
        & (
            (
                (hours >= p.min_hours.default)
                & (age >= p.min_age_without_children_or_disability)
            )
            | (
                (hours >= p.min_hours.lower)
                & (
                    (age >= p.min_hours.old_age)
                    | (
                        (age >= p.min_age)
                        & person("meets_wtc_disability_conditions", period)
                    )
                )
            )
        )
    )
    return np.where(independent, days, parent)


def included_children(benunit, period, parameters, remaining):
    """Reapply the two-child limit when an older child leaves."""
    person = benunit.members
    p = parameters(period).gov.dwp.tax_credits.child_tax_credit.limit
    own = person("is_CTC_child_limit_own_exception", period)
    order = birth_day(person, period) + 0.5 * own
    rank = person.get_rank(person.benunit, order, condition=remaining) + 1
    ordinary = remaining & ~(
        person("child_limit_adoption_exception", period)
        | person("child_limit_non_parental_caring_exception", period)
    )
    others = (benunit.project(benunit.sum(ordinary)) - ordinary <= 1) & bool(
        p.other_children_adopted_or_cared_for_exception
    )
    return benunit.sum(
        remaining
        & (
            (rank <= p.child_count)
            | own
            | others
            | person("is_CTC_child_limit_exempt", period)
        )
    )


def annual_child_element_days(benunit, period, parameters, durations):
    """Count from April, retaining school leavers' August end dates."""
    total = days_in_tax_year(period)
    count = benunit.sum(benunit.members("is_CTC_child_element_included", period))
    result = count * total
    for end in (august_days(period) - 1, august_days(period)):
        if np.any(durations == end):
            later = included_children(benunit, period, parameters, durations > end)
            result += (later - count) * (total - end)
            count = later
    return result


def child_element_days(benunit, period, parameters, durations):
    result = annual_child_element_days(benunit, period, parameters, durations)
    starts = birth_offsets(benunit.members, period, parameters)
    affected = benunit.any((starts > 0) & (durations > 0))
    if not affected.any():
        return result
    revised = 0
    for start, end, present in child_intervals(benunit, period, starts, durations):
        count = included_children(benunit, period, parameters, present)
        revised += count * (end - start)
    return np.where(affected, revised, result)


def child_intervals(benunit, period, starts, ends, *, care=False):
    """Advance each unit to its next event, grouping simultaneous births."""
    days = days_in_tax_year(period)
    weeks = week_starts(period, starts) if care else starts
    start = np.zeros(benunit.count, dtype=np.int64)
    while np.any(start < days):
        current = benunit.project(start)
        present = (starts <= current) & (current < ends)
        event = np.where(starts > current, starts, np.where(present, ends, days))
        event = np.where(weeks > current, weeks, event)
        # A family without members has no event: its minimum is infinite, and
        # some processors turn that into a negative whole number.
        end = np.minimum(benunit.min(event), days).astype(np.int64)
        if care:
            change = childcare_days(period)
            end = np.where(start < change, np.minimum(end, change), end)
        yield start, end, present
        start = end
