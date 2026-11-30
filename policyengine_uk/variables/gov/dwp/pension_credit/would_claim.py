from policyengine_uk.model_api import *


class would_claim_pc(Variable):
    label = "Would claim Pension Credit"
    documentation = (
        "Whether this benefit unit would claim Pension Credit if eligible. "
        "A situation or dataset can supply the flag. It defaults to true."
    )
    entity = BenUnit
    definition_period = YEAR
    value_type = bool

    default_value = True
