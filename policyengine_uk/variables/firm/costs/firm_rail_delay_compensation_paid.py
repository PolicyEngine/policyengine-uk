from policyengine_uk.model_api import *


class firm_rail_delay_compensation_paid(Variable):
    value_type = float
    entity = Firm
    label = "Delay compensation the firm bore on domestic rail services"
    documentation = (
        "An amount supplied, not a computed rule: delay compensation (such "
        "as Delay Repay) the firm paid passengers in the year on domestic "
        "rail services in Great Britain, net of anything the Department for "
        "Transport met under the firm's contract. The terms are set by "
        "contract, not law. A term of firm_penalties_and_awards through the "
        "fee table. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
