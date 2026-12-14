from policyengine_uk.model_api import *


class firm_partners(Variable):
    value_type = int
    entity = Firm
    label = "Firm partners"
    documentation = (
        "Number of partners who share a partnership's profit. The owner tax "
        "variables split the profit equally among them; a value below 1 "
        "counts as 1. Only partnerships read it: a sole trader has one owner."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
