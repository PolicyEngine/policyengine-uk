from policyengine_uk.model_api import *


class full_rate_vat_consumption(Variable):
    label = "Standard-rate VAT expenditure"
    documentation = (
        "Total household consumption multiplied by the household's "
        "estimated standard-rate share."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "currency-GBP"

    def formula(household, period, parameters):
        # If unknown, assume half of consumption is VAT full-rated.
        return household("consumption", period) * household(
            "full_rate_vat_expenditure_rate", period
        )
