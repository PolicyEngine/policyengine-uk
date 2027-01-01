from policyengine_uk.model_api import *


class owned_land(Variable):
    entity = Household
    label = "owned land value"
    documentation = (
        "Gross market value of UK land-only plots owned directly by the "
        "household, separate from the main home. Universal Credit shares it "
        "equally among the claimants and partners in the home. Where only one "
        "of them owns it, or the land is used wholly or mainly for the "
        "claimant's trade or otherwise disregarded under Schedule 10, enter the "
        "capital that counts for each family in uc_reported_capital, 0 if none "
        "does. There is no separate trade-use input."
    )
    unit = GBP
    definition_period = YEAR
    value_type = float
    quantity_type = STOCK
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
