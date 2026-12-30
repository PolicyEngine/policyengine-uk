from policyengine_uk.model_api import *

# The below variables follow the COICOP MECE categories.


class childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "childcare consumption"
    documentation = (
        "Total annual childcare spending. Universal Credit spreads this "
        "evenly over twelve assessment periods. Enter costs on each child "
        "to identify which charges stop counting from September."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
