from policyengine_uk.model_api import *


class meets_housing_benefit_additional_earnings_disregard_conditions(Variable):
    value_type = bool
    entity = BenUnit
    label = (
        "Meets a work condition for the Housing Benefit additional earnings disregard"
    )
    documentation = (
        "Whether the claimant or partner meets a modelled work condition for "
        "the additional earnings disregard. One claimant or partner can "
        "qualify by working at least 30 hours a week from age 25, by working "
        "at least 16 hours with a benefits disability indicator, or by "
        "working at least 16 hours in a lone-parent family or a couple with a "
        "child or young person. The regulations also list Working Tax Credit "
        "and ESA routes. The model tests whether net earnings cover the "
        "disregard in housing_benefit_applicable_income_disregard."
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
        family_with_child = (benunit("is_couple", period) & has_child) | benunit(
            "is_lone_parent", period
        )
        family_worker = family_with_child & benunit.any(works_lower_hours)
        # Para 17(2)(b)(iv)-(v) and 9(2)(b)(iv): the disabled person works.
        disabled_worker = benunit.any(
            works_lower_hours & person("is_disabled_for_benefits", period)
        )
        return aged_worker | family_worker | disabled_worker
