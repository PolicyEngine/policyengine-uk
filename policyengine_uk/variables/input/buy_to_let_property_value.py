from policyengine_uk.model_api import *


class buy_to_let_property_value(Variable):
    label = "Buy-to-let property value"
    documentation = (
        "Current market value of UK residential property the household lets "
        "for profit, before sale expenses and secured debt. This is the "
        "buy-to-let part of other_residential_property_value, which already "
        "includes it, so it should not exceed that value. No formula reads "
        "it: property wealth, land value and benefit capital use "
        "other_residential_property_value, so supplying this part changes "
        "no result. Values carried forward use the model's annual "
        "OBR house-price index, as other_residential_property_value does, "
        "so the part keeps its share of the total."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    default_value = 0
    uprating = "gov.economic_assumptions.indices.obr.house_prices"
