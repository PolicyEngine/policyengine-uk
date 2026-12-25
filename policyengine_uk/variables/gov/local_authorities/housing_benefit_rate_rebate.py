from policyengine_uk.model_api import *


def reported_rate_rebate(group, period):
    person = group.members
    return group.sum(
        person("housing_benefit_report_is_rate_rebate_only", period)
        * max_(person("housing_benefit_reported", period), 0)
    )


class housing_benefit_rate_rebate(Variable):
    value_type = float
    entity = Household
    label = "Reported Housing Benefit rate rebate"
    definition_period = YEAR
    unit = GBP
    documentation = (
        "Setting housing_benefit_report_is_rate_rebate_only makes a positive "
        "report reduce the Northern Ireland bill and excludes that family "
        "from Rate Relief with Universal Credit for the year. "
        "The separate simulated Housing Benefit award covers rent."
    )
    reference = (
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/12",
        "https://www.legislation.gov.uk/nisr/2006/406/regulation/12",
        "https://www.legislation.gov.uk/nisr/2008/124/regulation/8",
    )

    def formula(household, period, parameters):
        country = household("country", period)
        rebate = reported_rate_rebate(household, period)
        return where(country == country.possible_values.NORTHERN_IRELAND, rebate, 0)
