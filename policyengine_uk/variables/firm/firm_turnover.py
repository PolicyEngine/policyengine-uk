from policyengine_uk.model_api import *


class firm_turnover(Variable):
    value_type = float
    entity = Firm
    label = "Firm turnover"
    documentation = (
        "Value of the firm's sales of goods and services in the year, excluding VAT."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
