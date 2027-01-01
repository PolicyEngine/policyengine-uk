from policyengine_uk.model_api import *


class full_rate_vat_expenditure_rate(Variable):
    label = "Share of expenditure subject to standard-rate VAT"
    documentation = (
        "Share of household consumption subject to the standard rate of VAT. "
        "Include named hospitality and admissions on standard-rate days only. "
        "Exclude confirmed heating bills. A share of 0.5 uses the default "
        "estimate even when entered explicitly."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    default_value = 0.5
