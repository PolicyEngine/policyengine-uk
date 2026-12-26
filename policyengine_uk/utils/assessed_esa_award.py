"""The weeks of a contributory Employment and Support Allowance award worked
out from entered facts (``esa_contrib_use_assessed_award``)."""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, min_

from policyengine_uk.utils.supplied_inputs import is_supplied_input


def assessed_award_weeks(person, period):
    """Weeks of the award in the support group, in the work-related activity
    group and in the assessment phase: whole weeks, 52 at most between them.

    They are nil for a person who doesn't use the calculation or doesn't meet
    the conditions. A pension that reduces the award to nil leaves them as they
    are: it changes the amount payable, not the entitlement or the decision on
    limited capability for work (Welfare Reform Act 2007 ss. 1(2) and 2(1)(c)).
    """
    has_award = person("esa_contrib_use_assessed_award", period) & person(
        "esa_contrib_assessed_conditions_met", period
    )

    def entered(group):
        # The engine carries an input into later years that have none, and an
        # award's weeks belong to one year.
        name = f"esa_contrib_assessed_{group}_weeks"
        weeks = person(name, period)
        if not is_supplied_input(person, name, period, weeks):
            return person.empty_array()
        return has_award * max_(weeks, 0)

    # A year holds 52 whole weeks: keep the later groups' weeks first.
    support = min_(entered("support_group"), WEEKS_IN_YEAR)
    work_related = min_(entered("work_related_group"), WEEKS_IN_YEAR - support)
    assessment = min_(
        entered("assessment_phase"), WEEKS_IN_YEAR - support - work_related
    )
    return support, work_related, assessment


def at_least_half_the_year(weeks):
    """Whether a yes-or-no answer for the whole year is nearer the truth as
    yes, given the weeks for which it is known to hold."""
    return weeks >= WEEKS_IN_YEAR / 2


def esa_receipt_weeks(person, period):
    """A positive report has no dates. An assessed award has a duration."""
    paid = person("esa_contrib_reported_or_calculated", period) > 0
    assessed = person("esa_contrib_use_assessed_award", period)
    return paid * np.where(
        assessed, sum(assessed_award_weeks(person, period)), WEEKS_IN_YEAR
    )


def partial_esa_weeks(person, period):
    # Full-year exclusions already enter the qualifying young person tests.
    weeks = esa_receipt_weeks(person, period)
    age = person("age", period)
    return weeks * (weeks < WEEKS_IN_YEAR) * (age >= 16) * (age < 20)


def child_rate_weeks(person, period, index, limit=1):
    """Weeks in the first 'limit' places, allowing younger siblings to move up.

    Without dates, assume siblings' ESA spells start together. Re-rank only
    at the end of each distinct spell, preserving the scheme's tie breaks.
    """
    included = index > 0
    excluded = partial_esa_weeks(person, period) * included
    weeks = (included & (index <= limit)) * WEEKS_IN_YEAR
    start = 0
    for end in np.unique(excluded[excluded > 0]):
        present = included & (excluded < end)
        rank = person.get_rank(person.benunit, index, condition=present) + 1
        # Replace the original order for this interval.
        weeks = weeks + (end - start) * (
            (present & (rank <= limit)).astype(int) - (included & (index <= limit))
        )
        start = end
    return weeks
