from policyengine_uk.model_api import *


class firm_occupiers_loss_payments_received(Variable):
    value_type = float
    entity = Firm
    label = "Occupier's loss payments the firm received (memo)"
    documentation = (
        "An amount supplied, not a computed rule, and a memo in no total: "
        "occupier's loss payments the firm received in the year when land "
        "it occupied was compulsorily acquired. Compensation for a taking "
        "of property, not support. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
