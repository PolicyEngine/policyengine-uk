from policyengine_uk.model_api import *


class housing_costs(Variable):
    value_type = float
    entity = Household
    label = "Total housing costs"
    documentation = "Annual rent, mortgage payments and water and sewerage charges."
    definition_period = YEAR
    unit = GBP

    adds = [
        "rent_after_contributed_change",
        "mortgage",
        "water_and_sewerage_charges",
    ]
