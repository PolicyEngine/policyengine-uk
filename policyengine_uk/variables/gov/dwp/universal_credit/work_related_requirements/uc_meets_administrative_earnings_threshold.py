from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import whole_pence
from policyengine_uk.utils.uc_earnings_threshold import (
    as_entered,
    minimum_wage_in_october,
    year_at_weekly_threshold,
)
from policyengine_uk.utils.uc_work_related_requirements import claimants


def meets_threshold(person, period, parameters, single, couple):
    """Reg. 99(6), given the weekly amounts for one claimant and a couple, as
    exact fractions."""
    single = year_at_weekly_threshold(single, period.start.year)
    couple = year_at_weekly_threshold(couple, period.start.year)
    rules = threshold_rules(period, parameters)
    # A partner who cannot be a joint claimant is still a member of the couple.
    member = person("is_uc_assessed_claimant", period)
    in_couple = person.benunit.sum(member) == 2
    # Whole pence, so that two partners' pay adds up exactly.
    earnings = whole_pence(person("uc_gross_employed_earnings", period))
    own = (earnings >= single) & (~in_couple | rules.own_earnings_count_for_couples)
    combined = in_couple & (person.benunit.sum(earnings * member) >= couple)
    return claimants(person, period) & (own | combined)


def threshold_rules(period, parameters):
    """The threshold rules in force on 6 October, halfway through the year.

    They have changed part-way through several years. The usual reading, on 30
    April, would miss the change of 13 May 2024 for the whole of 2024-25.
    """
    return parameters(
        f"{period.start.year}-10-06"
    ).gov.dwp.universal_credit.work_requirements.administrative_earnings_threshold


class uc_meets_administrative_earnings_threshold(Variable):
    value_type = bool
    entity = Person
    label = (
        "Employed earnings reach the Universal Credit administrative earnings threshold"
    )
    documentation = (
        "Whether the claimant's own monthly employed earnings reach the "
        "administrative earnings threshold for one claimant, or a couple's "
        "combined employed earnings reach the threshold for a couple. The "
        "Secretary of State must not then impose a work search requirement. "
        "The thresholds are the pay for 18 and 29 hours a week at the "
        "national living wage since 13 May 2024. From November 2015 until 26 "
        "September 2022 a member of a couple could not reach the threshold "
        "by their own earnings, only by the couple's. Each year uses the "
        "rules in force on 6 October, halfway through it. For 2015-16 that is a "
        "comparison of weekly earnings, which a monthly one replaced in "
        "November 2015."
    )
    definition_period = YEAR
    reference = [
        dict(
            title="Universal Credit Regulations 2013 reg. 99(6)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/99",
        ),
        dict(
            title="Universal Credit Regulations 2013 reg. 6(1A)(b)",
            href="https://www.legislation.gov.uk/uksi/2013/376/regulation/6",
        ),
        dict(
            title="Universal Credit Regulations (Northern Ireland) 2016 reg. 97(14)",
            href="https://www.legislation.gov.uk/nisr/2016/216/regulation/97",
        ),
    ]

    def formula(person, period, parameters):
        # Before 26 September 2022: £5 or £10 a week above the personal
        # allowance in Jobseeker's Allowance. Both are yearly amounts.
        p = parameters(period).gov.dwp
        threshold = (
            p.universal_credit.work_requirements.administrative_earnings_threshold
        )
        addition = threshold.jobseekers_allowance_addition
        allowance = p.JSA.income
        return meets_threshold(
            person,
            period,
            parameters,
            single=as_entered(allowance.amount_over_25) + as_entered(addition.single),
            couple=as_entered(allowance.couple) + as_entered(addition.couple),
        )

    def formula_2022(person, period, parameters):
        hours = threshold_rules(period, parameters).hours
        # "The hourly rate set out in regulation 4" is the national living
        # wage, the scale's top rate, whatever the claimant's age.
        wage, _ = minimum_wage_in_october(period, parameters)
        national_living_wage = as_entered(wage.amounts[-1])
        return meets_threshold(
            person,
            period,
            parameters,
            single=national_living_wage * as_entered(hours.single),
            couple=national_living_wage * as_entered(hours.couple),
        )
