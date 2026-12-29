from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.num_disabled_claimants_or_partners_for_legacy_benefits import (
    has_award_for_legacy_disability_premium,
    meets_legacy_disability_premium_condition,
)


def meets_additional_earnings_disregard_conditions(
    benunit, period, parameters, family_with_child, disabled
):
    """Whether the claimant or partner meets a work condition.

    The pension-age Council Tax Reduction schemes share these conditions but
    have their own definitions of family and lone parent, so the caller says
    whether the benefit unit is a couple with a child or young person, or a
    lone parent (family_with_child), and which people count as disabled.
    """
    p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
    person = benunit.members
    claimant_or_partner = person("is_claimant_or_partner", period)
    hours = person("weekly_hours", period)
    works_hours = claimant_or_partner & (hours >= p.worker_hours)
    works_lower_hours = claimant_or_partner & (hours >= p.worker_hours_lower)
    # Para 17(2)(b)(i) and 9(2)(b)(i): one person meets both tests.
    aged_worker = benunit.any(works_hours & (person("age", period) >= p.worker_age))
    # Para 17(2)(b)(ii)-(iii) and 9(2)(b)(ii)-(iii).
    family_worker = family_with_child & benunit.any(works_lower_hours)
    # Para 17(2)(b)(iv)-(v) and 9(2)(b)(iv): the disabled person works.
    disabled_worker = benunit.any(works_lower_hours & disabled)
    return aged_worker | family_worker | disabled_worker


def meets_housing_benefit_conditions(benunit, period, parameters, disabled):
    """The work conditions with Housing Benefit's own family with a child."""
    has_child = benunit.any(
        benunit.members("is_child_or_young_person_for_housing_benefit", period)
    )
    family_with_child = (benunit("is_couple", period) & has_child) | benunit(
        "is_housing_benefit_lone_parent", period
    )
    return meets_additional_earnings_disregard_conditions(
        benunit, period, parameters, family_with_child, disabled
    )


class meets_housing_benefit_additional_earnings_disregard_conditions(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "meets a work condition for the Housing Benefit additional earnings disregard"
    )
    documentation = (
        "Whether the claimant or partner meets one of the work conditions for "
        "the additional earnings disregard: aged at least 25 and working at "
        "least 30 hours a week; a couple with a child or young person, or a "
        "lone parent, with someone working at least 16 hours; or a disabled "
        "claimant or partner working at least 16 hours. At working age that "
        "person must meet the disability premium's own conditions (paragraph "
        "17(2)(b)(iv) and (v)). Under the pension-age regulations the same "
        "awards count without the premium's age limit (paragraphs 9(2)(b)(iv) "
        "and 5(1)). Membership of the "
        "work-related activity group and the support component are not "
        "modelled. Nor is the Working Tax Credit 30 hour element route "
        "(paragraph 17(2)(a) and 9(2)(a)); beyond the routes above it covers "
        "only a couple whose 30-hour worker is under 25 and whose partner is "
        "aged at least 60 and works 16 hours, and a disability that meets the "
        "Working Tax Credit test but not the disability premium one, and no "
        "tax credit can be claimed for 2025-26 onwards. The 50 plus element "
        "route (paragraph 17(2)(c) and 9(2)(c)) ended with the element on 6 "
        "April 2012. The net earnings test is applied in "
        "housing_benefit_applicable_income_disregard. Only the claimant's and "
        "partner's hours count (is_claimant_or_partner), and the child or "
        "young person test uses the Housing Benefit definition "
        "(is_child_or_young_person_for_housing_benefit)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/9",
    )

    def formula(benunit, period, parameters):
        # The model has no rates of the disability awards before 2015.
        return meets_housing_benefit_conditions(
            benunit,
            period,
            parameters,
            benunit.members("is_disabled_for_benefits", period),
        )

    def formula_2015(benunit, period, parameters):
        person = benunit.members
        pension_age_regulations = benunit.project(
            benunit("housing_benefit_pension_age_regulations_apply", period)
        )
        disabled = meets_legacy_disability_premium_condition(
            person, period, parameters
        ) | (
            pension_age_regulations
            & has_award_for_legacy_disability_premium(person, period, parameters)
        )
        return meets_housing_benefit_conditions(benunit, period, parameters, disabled)
