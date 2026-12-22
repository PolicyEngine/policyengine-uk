from policyengine_uk.model_api import *


class firm_daf_children(Variable):
    value_type = float
    entity = Firm
    label = "Children for whom the disability access fund was paid"
    documentation = (
        "The number of funded children in receipt of Disability Living "
        "Allowance for whom the firm received the disability access fund in "
        "the year (England). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
