from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input


def weeks_entered_for_this_year(person, name, period):
    """Whole weeks entered for the period itself. The engine carries an input
    into later years that have none, and an award's weeks are paid once."""
    weeks = person(name, period)
    if not is_supplied_input(person, name, period, weeks):
        return person.empty_array()
    return max_(weeks, 0)


class esa_contrib_calculated(Variable):
    value_type = float
    entity = Person
    label = (
        "Contributory Employment and Support Allowance worked out from entered facts"
    )
    documentation = (
        "The weekly award for each group times the weeks entered for it, up "
        "to 52 in all. After the assessment phase everyone gets the main "
        "rate, and people in the support group get the support component. "
        "Before April 2017 the work-related activity group had its own "
        "component. In the assessment phase people under 25 get a lower "
        "rate. Half of a weekly pension above £85 comes off each week's "
        "award, with a fraction of a penny left out of the reduction (reg. "
        "4). Age is read on 6 October. Not modelled: the contribution and "
        "capability tests, part weeks, sanctions, hospital and prison rules, "
        "and people who kept the work-related activity component after 3 "
        "April 2017."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "esa_contrib_use_assessed_award"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/5/section/2",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/62",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/67",
    )

    # The rates start in April 2015.
    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dwp.ESA.contrib
        support, work_related, assessment = (
            weeks_entered_for_this_year(
                person, f"esa_contrib_assessed_{group}_weeks", period
            )
            for group in ("support_group", "work_related_group", "assessment_phase")
        )
        # A year holds 52 whole weeks: keep the later groups' weeks first.
        support = min_(support, WEEKS_IN_YEAR)
        work_related = min_(work_related, WEEKS_IN_YEAR - support)
        assessment = min_(assessment, WEEKS_IN_YEAR - support - work_related)

        # Reg. 62(1)(b)(ii).
        assessment_rate = where(
            person("age", period) < p.higher_rate_age,
            p.assessment_phase_rate_under_25,
            p.main_rate,
        )
        # Reg. 67, in whole pence; reg. 4 leaves a fraction out where that
        # helps the claimant. Rounding first removes float32 noise.
        pension = np.round(
            person("esa_contrib_assessed_weekly_pension", period).astype(float), 2
        )
        reduction_in_pence = (
            100 * p.pension_reduction_rate * max_(pension - p.pension_disregard, 0)
        )
        reduction = np.floor(np.round(reduction_in_pence, 4)) / 100
        award = sum(
            weeks * max_(rate - reduction, 0)
            for weeks, rate in (
                (support, p.main_rate + p.support_component),
                (work_related, p.main_rate + p.work_related_activity_component),
                (assessment, assessment_rate),
            )
        )
        return person("esa_contrib_assessed_conditions_met", period) * award
