from policyengine_uk.model_api import *


class net_financial_wealth(Variable):
    label = "Net financial wealth"
    documentation = (
        "The household's supplied financial wealth after financial liabilities."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
