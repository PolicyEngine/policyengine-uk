from policyengine_uk.model_api import *


class firm_citb_interior_systems_apprentices(Variable):
    value_type = float
    entity = Firm
    label = "Interior systems apprentices with the CITB uplift"
    documentation = (
        "The number of interior systems (dry lining) apprentices for whom "
        "the firm received the CITB uplift in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
