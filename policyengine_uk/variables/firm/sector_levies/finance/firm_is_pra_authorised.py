from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_is_pra_authorised(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a PRA-authorised person"
    documentation = (
        "Whether the firm is a PRA-authorised person (a bank, building "
        "society, credit union, insurer or designated investment firm). It "
        "pays the PRA periodic fees and the FCA's PRA-authorised minimum "
        "fee. Defaults to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = (
        "https://www.prarulebook.co.uk/pra-rules/fees",
        "https://handbook.fca.org.uk/handbook/fees4/fees4s20",
    )
