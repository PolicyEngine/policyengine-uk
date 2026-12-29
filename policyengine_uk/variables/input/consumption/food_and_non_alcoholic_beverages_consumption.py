from policyengine_uk.model_api import *

# The below variables follow the COICOP MECE categories.


class food_and_non_alcoholic_beverages_consumption(Variable):
    entity = Household
    label = "Food and non-alcoholic beverage consumption"
    documentation = "Annual household spending on food and non-alcoholic beverages."
    unit = GBP
    definition_period = YEAR
    value_type = float
    quantity_type = FLOW
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
