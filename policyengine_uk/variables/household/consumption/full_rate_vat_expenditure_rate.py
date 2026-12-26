from policyengine_uk.model_api import *


class full_rate_vat_expenditure_rate(Variable):
    label = "Share of expenditure subject to standard-rate VAT"
    documentation = (
        "Share of household consumption subject to the standard rate of VAT. "
        "The model assumes half unless the caller or dataset supplies a share."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    default_value = 0.5
