from policyengine_uk.model_api import *


class non_residential_property_purchased(Variable):
    label = "Non-residential property bought"
    documentation = (
        "The price paid for the purchase of a non-residential property in the "
        "year. Only include the value of a single purchase. A main-residence "
        "purchase (property_purchased) does not imply one: the household's "
        "stock of non-residential property (non_residential_property_value) is "
        "not a purchase, so this is nil unless set directly or by a dataset "
        "that imputes non-residential purchases. "
        "In a simulation of a household situation, it applies only to the "
        "year it is entered for, so one purchase is taxed once. Enter a "
        "purchase in another year for that year. Otherwise no later purchase "
        "is assumed. Enter the model year. A month or day keeps the previous "
        "annual result (often no tax) and adds nothing in later years. "
        "A 1 January start selects the named year. In a dataset "
        "it carries into later years, where the buyers stand for each later "
        "year's buyers."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable=baseline_variable)
        # Preserve pence above a band's limit, which until 16 March 2016 moved
        # the rate on the whole price.
        self.dtype = np.float64
