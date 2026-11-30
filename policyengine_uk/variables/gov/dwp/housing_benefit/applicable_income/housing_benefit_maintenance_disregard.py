from policyengine_uk.model_api import *


class housing_benefit_maintenance_disregard(Variable):
    value_type = float
    entity = BenUnit
    label = "Housing Benefit maintenance disregard"
    documentation = (
        "Annual disregard of the claimant's and partner's spousal maintenance "
        "when the family includes a child or young person. The model pools "
        "their payments, disregards up to £15 a week and treats the rest as "
        "income. The input combines payments without identifying the payer as "
        "a current or former partner. Child maintenance lies outside the "
        "countable income calculation."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/5/paragraph/47",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/5/paragraph/20",
        "https://www.legislation.gov.uk/nisr/2006/405/schedule/6/paragraph/49",
        "https://www.legislation.gov.uk/nisr/2006/406/schedule/6/paragraph/21",
    )

    def formula(benunit, period, parameters):
        p = parameters(period).gov.dwp.housing_benefit.means_test
        person = benunit.members
        maintenance = benunit.sum(
            max_(0, person("spousal_maintenance_income", period))
            * person("is_claimant_or_partner", period)
        )
        has_child = benunit.any(
            person("is_child_or_young_person_for_legacy_benefits", period)
        )
        return where(
            has_child,
            min_(maintenance, p.maintenance_disregard * WEEKS_IN_YEAR),
            0,
        )
