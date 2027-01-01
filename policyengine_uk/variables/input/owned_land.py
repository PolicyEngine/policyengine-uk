from policyengine_uk.model_api import *


class owned_land(Variable):
    entity = Household
    label = "owned land value"
    documentation = (
        "Gross market value of UK land-only plots owned directly by the "
        "household, separate from the main home. For Universal Credit, leave "
        "out land used for the claimant's trade and other holdings disregarded "
        "under Schedule 10. There is no separate trade-use input."
    )
    unit = GBP
    definition_period = YEAR
    value_type = float
    quantity_type = STOCK
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
