from policyengine_uk.model_api import *

# The below variables follow the COICOP MECE categories.


class childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "childcare consumption"
    documentation = (
        "Total annual childcare spending. Universal Credit spreads this "
        "evenly over twelve assessment periods. Enter costs on each child "
        "to identify which charges stop counting from September. "
        "Working Tax Credit needs each child's weekly charge times 52, "
        "while other programmes use actual spending, so one entry cannot "
        "represent both for care starting partway through the year at birth."
    )
    definition_period = YEAR
    unit = GBP
    uprating = "gov.economic_assumptions.indices.obr.consumer_price_index"
