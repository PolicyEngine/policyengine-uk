from policyengine_uk.model_api import *


class meets_housing_benefit_additional_earnings_disregard_conditions(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "Meets a work condition for the Housing Benefit additional earnings disregard"
    )
    documentation = (
        "Whether the claimant or partner meets a work condition for the "
        "additional earnings disregard. The conditions cover workers aged 25 "
        "or older working at least 30 hours, qualifying families or disabled "
        "workers working at least 16 hours, and qualifying Working Tax Credit "
        "30-hour awards while tax credits were active. Each individual work "
        "test uses that person’s own hours and circumstances. The net "
        "earnings and childcare test takes place in the earnings disregard."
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
        hours = person("weekly_hours", period)
        works_hours = claimant_or_partner & (hours >= p.worker_hours)
        works_lower_hours = claimant_or_partner & (hours >= p.worker_hours_lower)
        # Para 17(2)(b)(i) and 9(2)(b)(i): one person meets both tests.
        aged_worker = benunit.any(works_hours & (person("age", period) >= p.worker_age))
        # Para 17(2)(b)(ii)-(iii) and 9(2)(b)(ii)-(iii).
        has_child = benunit.any(
            person("is_child_or_young_person_for_legacy_benefits", period)
        )
        couple = benunit("is_couple", period)
        pension_age = benunit("housing_benefit_pension_age_regulations_apply", period)
        family_premium = ~pension_age & (
            benunit("housing_benefit_family_premium", period) > 0
        )
        family_with_child = (couple & (has_child | family_premium)) | benunit(
            "is_lone_parent", period
        )
        family_worker = family_with_child & benunit.any(works_lower_hours)
        # Para 17(2)(b)(iv)-(v) and 9(2)(b)(iv): the disabled person works.
        working_age_disability = person("is_disabled_for_benefits", period) | person(
            "housing_benefit_esa_earnings_disregard_group", period
        )
        disability = where(
            benunit.project(pension_age),
            person("housing_benefit_pension_age_disability_earnings_condition", period),
            working_age_disability,
        )
        disabled_worker = benunit.any(works_lower_hours & disability)

        tax_credit_worker = False
        if parameters(period).gov.dwp.tax_credits.active:
            # Regulation 20(1)(c) of the Working Tax Credit Regulations.
            child_for_tax_credits = benunit.any(
                person(
                    "is_child_or_qualifying_young_person_for_child_tax_credit", period
                )
            )
            couple_aggregates_hours = (
                couple
                & child_for_tax_credits
                & benunit.any(works_lower_hours)
                & (benunit.sum(hours * claimant_or_partner) >= p.worker_hours)
            )
            tax_credit_worker = (benunit("working_tax_credit", period) > 0) & (
                benunit.any(works_hours) | couple_aggregates_hours
            )
        return aged_worker | family_worker | disabled_worker | tax_credit_worker
