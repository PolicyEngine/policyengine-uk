from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.high_value_council_tax_surcharge_liability import (
    surcharge_on_home,
)


class high_value_council_tax_surcharge_additional_home(Variable):
    value_type = float
    entity = Household
    label = "High Value Council Tax Surcharge owed on an additional home"
    documentation = (
        "The part of high_value_council_tax_surcharge_liability that the "
        "household owes on the home in additional_home_value, where "
        "additional_home_country is England. That home has its own band, "
        "whatever the household's main residence is worth and whether it owns "
        "or rents it. It cannot be deferred: deferral is for an owner's main "
        "home. The 100% premium on a home left empty and substantially "
        "unfurnished for 12 months or more is not modelled, and nor are "
        "discounts."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response",
    ]

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return 0
        return surcharge_on_home(
            household("additional_home_value", period),
            household("additional_home_country", period),
            period,
            parameters,
        )
