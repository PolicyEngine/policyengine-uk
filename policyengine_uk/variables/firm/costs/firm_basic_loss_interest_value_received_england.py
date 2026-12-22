from policyengine_uk.model_api import *


class firm_basic_loss_interest_value_received_england(Variable):
    value_type = float
    entity = Firm
    label = "Value of interests worth up to £1,000,000 for which the firm received a basic loss payment (england)"
    documentation = (
        "The value of the firm's interests worth up to £1,000,000 that were "
        "compulsorily acquired in the year and for which it received a "
        "basic loss payment (England, notice from 18 February 2026). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
