from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.applicable_income._earnings_disregard_conditions import (
    meets_additional_earnings_disregard_hours,
    pensioner_esa_earnings_disregard_qualifies,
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
        "claimant or partner working at least 16 hours. Disability uses the "
        "input the model uses for the disability premium, ESA support "
        "qualification or, for working-age claims, work-related activity group membership. "
        "The pension-age rules also recognise main-phase ESA and LCW or LCWRA "
        "after assessment or under the applicable regulation 7 exception. "
        "The model omits the Working Tax Credit 30 hour element route "
        "(paragraph 17(2)(a) and 9(2)(a)); beyond the routes above it covers "
        "only a couple whose 30-hour worker is under 25 and whose partner is "
        "aged at least 60 and works 16 hours, and a disability that meets the "
        "Working Tax Credit test but not the disability premium one, and no "
        "tax credit can be claimed for 2025-26 onwards. The 50 plus element "
        "route (paragraph 17(2)(c) and 9(2)(c)) ended with the element on 6 "
        "April 2012. The net earnings test is applied in "
        "housing_benefit_applicable_income_disregard. Only the claimant's and "
        "partner's hours count (is_claimant_or_partner), and the child or "
        "young person test uses the legacy benefits definition "
        "(is_child_or_young_person_for_legacy_benefits)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/4/paragraph/17",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/5/paragraph/17",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/5/paragraph/9",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test.income_disregard
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        has_child = benunit.any(
            person("is_child_or_young_person_for_legacy_benefits", period)
        )
        family_with_child = (benunit("is_couple", period) & has_child) | benunit(
            "is_lone_parent", period
        )
        esa = person("housing_benefit_esa_support_qualifies", period) | where(
            benunit.project(
                benunit("housing_benefit_pension_age_regulations_apply", period)
            ),
            pensioner_esa_earnings_disregard_qualifies(person, period),
            person("housing_benefit_esa_work_related_activity_group", period),
        )
        return meets_additional_earnings_disregard_hours(
            benunit,
            period,
            p,
            claimant_or_partner,
            person("is_disabled_for_benefits", period) | esa,
            family_with_child,
        )
