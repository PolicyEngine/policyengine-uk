from policyengine_uk.model_api import *


class firm_sba_qualifying_cost_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm structures and buildings qualifying cost brought forward"
    documentation = "Qualifying cost of non-residential structures and buildings brought into use in earlier years on which the structures and buildings allowance is still being claimed. It gets a full year's allowance, so leave it at 0 in 2018-19, when the allowance started."
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
