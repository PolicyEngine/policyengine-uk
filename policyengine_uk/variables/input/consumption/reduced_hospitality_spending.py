from policyengine_uk.model_api import *


class reduced_hospitality_spending(Variable):
    label = "Actual qualifying spending in the reduced-rate period excluding VAT"
    documentation = (
        "Of the two qualifying annual amounts combined, how much fell in the "
        "reduced-rate period (15 July 2020 to 30 September 2021, or "
        "25 June to 1 September 2026)? Include only eligible tickets. Capped at the "
        "combined total. Leave unset (-1) to spread remaining spending evenly."
    )
    entity = Household
    value_type = float
    default_value = -1
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
