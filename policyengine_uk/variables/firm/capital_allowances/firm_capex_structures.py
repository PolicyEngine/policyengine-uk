from policyengine_uk.model_api import *


class firm_capex_structures(Variable):
    value_type = float
    entity = Firm
    label = "Firm structures and buildings expenditure"
    documentation = (
        "Qualifying cost of non-residential structures and buildings whose "
        "structures and buildings allowance starts this year, whenever the "
        "money was spent: the allowance starts on the later of first "
        "qualifying use and the spend. firm_sba_first_year_use_share "
        "apportions the first year."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
