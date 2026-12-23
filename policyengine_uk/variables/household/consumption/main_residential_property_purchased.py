from policyengine_uk.model_api import *


class main_residential_property_purchased(Variable):
    label = "Residential property bought (main)"
    documentation = "The price paid for the purchase of a residential property in the year, for use as a main residence. Only include the value of a single purchase."
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Preserve pence when testing the SDLT first-time buyer price cap.
        self.dtype = np.float64

    def formula(household, period):
        property_purchased = household("property_purchased", period)
        main_residence_value = household("main_residence_value", period)
        return main_residence_value * property_purchased
