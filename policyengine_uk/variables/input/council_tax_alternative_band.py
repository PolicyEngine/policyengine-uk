from policyengine_uk.model_api import *
from policyengine_uk.variables.input.council_tax_band import CouncilTaxBand


class council_tax_alternative_band(Variable):
    label = "Council tax band after disabled band reduction"
    documentation = (
        "The alternative valuation band assigned under a council tax disabled "
        "band reduction. It defaults to the property's ordinary valuation band."
    )
    entity = Household
    definition_period = YEAR
    value_type = Enum
    possible_values = CouncilTaxBand
    default_value = CouncilTaxBand.D

    def formula(household, period, parameters):
        return household("council_tax_band", period)
