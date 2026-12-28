from policyengine_uk.model_api import *
from policyengine_uk.utils.assessed_esa_award import (
    assessed_award_weeks,
    assessed_weekly_pension,
)


class esa_contrib_calculated(Variable):
    value_type = float
    entity = Person
    label = (
        "Contributory Employment and Support Allowance worked out from entered facts"
    )
    documentation = (
        "For a complete year, the weekly rate times weeks in each phase, up "
        "to 52 in all. After the assessment phase everyone gets the main "
        "rate, and people in the support group get the support component. "
        "Before April 2017 the work-related activity group had its own "
        "component. In 2017-18 the support component is £36.55 for a claim "
        "from before 3 April 2017 and £36.20 for a later one, which is what "
        "assessment weeks in that year show. "
        "In the assessment phase people under 25 get a lower "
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
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/62",
        "https://www.legislation.gov.uk/uksi/2013/379/regulation/67",
    )

    # The rates start in April 2015.
    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.dwp.ESA.contrib
        support, work_related, assessment = assessed_award_weeks(person, period)

        # Reg. 62(1)(b)(ii).
        assessment_rate = where(
            person("age", period) < p.higher_rate_age,
            p.assessment_phase_rate_under_25,
            p.main_rate,
        )
        # Reg. 67, in whole pence; reg. 4 leaves a fraction out where that
        # helps the claimant. Rounding first removes float32 noise.
        pension = np.round(assessed_weekly_pension(person, period).astype(float), 2)
        reduction_in_pence = (
            100 * p.pension_reduction_rate * max_(pension - p.pension_disregard, 0)
        )
        reduction = np.floor(np.round(reduction_in_pence, 4)) / 100
        # Reg. 62(2). An award with an assessment phase in the year began in it, so
        # it doesn't have the rate saved for claims from before 3 April 2017.
        support_component = (
            p.support_component + (assessment == 0) * p.support_component_saved_addition
        )
        return sum(
            weeks * max_(rate - reduction, 0)
            for weeks, rate in (
                (support, p.main_rate + support_component),
                (work_related, p.main_rate + p.work_related_activity_component),
                (assessment, assessment_rate),
            )
        )
