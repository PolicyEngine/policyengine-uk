from policyengine_uk.model_api import *


class firm_sba_special_tax_site_cost_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Structures cost brought forward at the special tax site rate"
    documentation = (
        "The part of firm_sba_qualifying_cost_brought_forward that is special "
        "tax site qualifying expenditure still within its 10-year allowance "
        "period (CAA 2001 s.270AA(2A)). It gets 10% a year; the rest of the "
        "cost brought forward gets the ordinary rate. Capped at the total "
        "cost brought forward."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2001/2/section/270AA"
