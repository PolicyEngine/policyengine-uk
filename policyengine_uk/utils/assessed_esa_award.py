"""The weeks of a contributory Employment and Support Allowance award worked
out from entered facts (``esa_contrib_use_assessed_award``)."""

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
