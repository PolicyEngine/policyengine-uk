from policyengine_uk.model_api import *


class CouncilTaxBand(Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"
    F = "F"
    G = "G"
    H = "H"
    I = "I"


class council_tax_band(Variable):
    value_type = Enum
    possible_values = CouncilTaxBand
    default_value = CouncilTaxBand.D
    entity = Household
    label = "Council Tax band"
    documentation = (
        "The band shown for the home in the valuation list. Don't lower it for "
        "the disabled band reduction: set "
        "has_council_tax_disabled_band_reduction instead."
    )
    definition_period = YEAR
