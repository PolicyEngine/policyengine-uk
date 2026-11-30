from policyengine_uk.model_api import *


class gross_financial_wealth(Variable):
    label = "Gross financial wealth"
    documentation = "The household's supplied financial asset value before debts."
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = STOCK
    uprating = "gov.economic_assumptions.indices.obr.per_capita.gdp"
