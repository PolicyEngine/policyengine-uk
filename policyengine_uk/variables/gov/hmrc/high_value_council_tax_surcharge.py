from policyengine_uk.model_api import *


class high_value_council_tax_surcharge(Variable):
    value_type = float
    entity = Household
    label = "High Value Council Tax Surcharge"
    documentation = (
        "The High Value Council Tax Surcharge counted in tax totals and net "
        "income. By default it is all the household owes for the year "
        "(high_value_council_tax_surcharge_liability): a deferred charge is "
        "still owed. Where gov.hmrc.council_tax.high_value_surcharge.deferral."
        "deduct_from_tax is true, it is what the household pays in the year, "
        "the amount owed less high_value_council_tax_surcharge_deferred."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/high-value-council-tax-surcharge",
        "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response",
    ]

    def formula(household, period, parameters):
        liability = household("high_value_council_tax_surcharge_liability", period)
        p = parameters(period).gov.hmrc.council_tax.high_value_surcharge.deferral
        if not p.deduct_from_tax:
            return liability
        return liability - household(
            "high_value_council_tax_surcharge_deferred", period
        )
