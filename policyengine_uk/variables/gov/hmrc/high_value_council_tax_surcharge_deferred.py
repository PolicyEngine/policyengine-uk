from policyengine_uk.model_api import *


class high_value_council_tax_surcharge_deferred(Variable):
    value_type = float
    entity = Household
    label = "High Value Council Tax Surcharge deferred in the year"
    documentation = (
        "The part of this year's High Value Council Tax Surcharge that the "
        "household defers until it sells or otherwise passes on the home: the "
        "amount owed, where the household is eligible, times the take-up share. "
        "With a take-up share below 1 this is an average over eligible "
        "households, not what any one of them defers. It is not in the tax "
        "totals. It leaves out earlier years' deferred charges, and interest, "
        "whose rate regulations will set."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response"

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return 0
        p = parameters(period).gov.hmrc.council_tax.high_value_surcharge.deferral
        liability = household("high_value_council_tax_surcharge_liability", period)
        eligible = household(
            "high_value_council_tax_surcharge_deferral_eligible", period
        )
        return liability * eligible * p.take_up
