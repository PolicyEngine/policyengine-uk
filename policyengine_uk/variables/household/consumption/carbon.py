from policyengine_uk.model_api import *
from policyengine_uk.utils.carbon import CARBON_CATEGORIES, emissions_from_spending


class carbon_consumption(Variable):
    entity = Household
    label = "Household consumption carbon footprint"
    documentation = (
        "The sum of household spending in each category multiplied by the "
        "corresponding tonnes of carbon dioxide per pound spent."
    )
    unit = "tonne CO2"
    definition_period = YEAR
    value_type = float

    def formula(household, period, parameters):
        spending_by_category = {
            category: household(category, period) for category in CARBON_CATEGORIES
        }
        return emissions_from_spending(spending_by_category, parameters, period)
