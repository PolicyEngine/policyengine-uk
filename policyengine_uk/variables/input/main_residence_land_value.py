from policyengine_uk.model_api import *


class main_residence_land_value(Variable):
    label = "Main residence land value"
    documentation = (
        "Land component already included in main_residence_value. This value, "
        "including zero, replaces the main-home regional estimate in "
        "household_land_value only when main_residence_land_value_supplied "
        "is true. The default zero does not establish that a value is supplied. "
        "Values carried forward use the same annual OBR house-price index as "
        "main_residence_value, holding the supplied land share fixed. "
        "This component adds nothing to property wealth or benefit capital."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    uprating = "gov.economic_assumptions.indices.obr.house_prices"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Match the containing property's storage precision during projection.
        self.dtype = np.float64
