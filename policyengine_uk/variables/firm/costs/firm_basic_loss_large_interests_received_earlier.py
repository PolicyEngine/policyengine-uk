from policyengine_uk.model_api import *


class firm_basic_loss_large_interests_received_earlier(Variable):
    value_type = float
    entity = Firm
    label = "Interests worth more than £1,000,000 for which the firm received a basic loss payment (earlier)"
    documentation = (
        "The number of the firm's interests worth more than £1,000,000 for "
        "which it received a basic loss payment in the year (Wales, or "
        "England with an earlier notice). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
