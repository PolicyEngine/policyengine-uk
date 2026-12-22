from policyengine_uk.model_api import *


class firm_occupiers_loss_payments_paid(Variable):
    value_type = float
    entity = Firm
    label = "Occupier's loss payments the firm paid"
    documentation = (
        "An amount supplied, not a computed rule: occupier's loss payments "
        "(Land Compensation Act 1973 ss.33B and 33C) the firm paid in the "
        "year as a body acquiring land. Each is the highest of a share of "
        "the value, a land amount and a buildings amount, for each "
        "interest: England from 18 February 2026 7.5% up to £75,000; Wales "
        "and earlier English notices 2.5% up to £25,000. A term of "
        "firm_penalties_and_awards through the fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
