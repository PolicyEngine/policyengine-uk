from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class LFASSFragilityArea(Enum):
    STANDARD = "Standard area"
    FRAGILE_MAINLAND = "Fragile mainland area"
    VERY_FRAGILE_ISLAND = "Very fragile or island area"


class firm_lfass_fragility_area(Variable):
    value_type = Enum
    possible_values = LFASSFragilityArea
    default_value = LFASSFragilityArea.STANDARD
    entity = Firm
    label = "LFASS fragility area of the firm's holding"
    documentation = (
        "The fragility area of the firm's holding under Scotland's Less "
        "Favoured Area Support Scheme, which sets the rate per adjusted "
        "hectare: standard, fragile mainland, or very fragile or island. "
        "The model assumes the whole holding is in one area. Read by "
        "firm_lfass_receipt. Defaults to standard."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.ruralpayments.org/topics/all-schemes/lfass/less-favoured-area-support-scheme-full-guidance/"
