from policyengine_uk.model_api import *


class firm_wales_disabled_apprentices_recruited(Variable):
    value_type = float
    entity = Firm
    label = "Disabled apprentices recruited with the Welsh incentive"
    documentation = (
        "The number of disabled apprentices at levels 2 to 5 the firm "
        "recruited in Wales in the year for whom it received the Welsh "
        "Government incentive. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
