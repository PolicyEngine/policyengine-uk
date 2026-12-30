from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.hmrc.high_value_council_tax_surcharge_deferral_eligible import (
    main_home_liability,
    surcharge_abolished,
)


class high_value_council_tax_surcharge_deferred(Variable):
    value_type = float
    entity = Household
    label = "High Value Council Tax Surcharge deferred in the year"
    documentation = (
        "The part of this year's High Value Council Tax Surcharge that the "
        "household defers until it sells or otherwise passes on the home, or "
        "chooses to pay sooner: the amount owed on its main home, where the "
        "household is eligible, times the take-up share, which must be from 0 "
        "to 1. The amount owed on an additional home cannot be deferred. "
        "With a take-up share below 1 this is an average over eligible "
        "households, not what any one of them defers. By default the "
        "high_value_council_tax_surcharge in the tax totals includes this "
        "amount; where gov.hmrc.council_tax.high_value_surcharge.deferral."
        "deduct_from_tax is true, it does not. The deferred amount is nil "
        "where a reform abolishes the surcharge. It leaves out earlier years' "
        "deferred charges, and interest, whose rate regulations will set."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.gov.uk/government/consultations/high-value-council-tax-surcharge/outcome/high-value-council-tax-surcharge-summary-of-responses-and-government-response"

    def formula(household, period, parameters):
        if period.start.year < 2028:
            return 0
        if surcharge_abolished(household, period, parameters):
            return 0
        p = parameters(period).gov.hmrc.council_tax.high_value_surcharge.deferral
        if not 0 <= p.take_up <= 1:
            raise ValueError(
                "gov.hmrc.council_tax.high_value_surcharge.deferral.take_up is a "
                f"share, so it must be from 0 to 1, not {p.take_up}."
            )
        eligible = household(
            "high_value_council_tax_surcharge_deferral_eligible", period
        )
        return main_home_liability(household, period) * eligible * p.take_up
