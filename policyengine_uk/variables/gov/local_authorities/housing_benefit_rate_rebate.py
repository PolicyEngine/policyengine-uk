from policyengine_uk.model_api import *


class housing_benefit_rate_rebate(Variable):
    value_type = float
    entity = Household
    label = "Reported Housing Benefit rate rebate"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Only explicitly rate-only reports reduce the Northern Ireland bill. "
        "The separate simulated Housing Benefit award covers rent."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/12",
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/8",
    )

    def formula(household, period, parameters):
        person = household.members
        country = household("country", period)
        rebate = household.sum(
            person("housing_benefit_report_is_rate_rebate_only", period)
            * max_(person("housing_benefit_reported", period), 0)
        )
        return where(country == country.possible_values.NORTHERN_IRELAND, rebate, 0)
