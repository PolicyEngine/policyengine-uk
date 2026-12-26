from policyengine_uk.model_api import *


class main_residence_value(Variable):
    label = "main residence value"
    documentation = (
        "Total value of the main residence. Set tenure_type to an owner tenure "
        "for owner-only charges such as the High Value Council Tax Surcharge. "
        "Excluded from Universal Credit capital under Schedule 10 paragraph 1. "
        "Values carried forward use the model's annual OBR house-price index."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    uprating = "gov.economic_assumptions.indices.obr.house_prices"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Preserve pence when this value supplies the main-home purchase price.
        self.dtype = np.float64
