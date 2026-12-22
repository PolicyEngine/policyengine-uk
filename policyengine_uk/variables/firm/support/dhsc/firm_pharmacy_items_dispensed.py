from policyengine_uk.model_api import *


class firm_pharmacy_items_dispensed(Variable):
    value_type = float
    entity = Firm
    label = "NHS items dispensed"
    documentation = (
        "The number of NHS prescription items the firm dispensed in England "
        "in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
