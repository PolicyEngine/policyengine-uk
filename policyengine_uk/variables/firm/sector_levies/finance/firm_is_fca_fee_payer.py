from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_is_fca_fee_payer(Variable):
    value_type = bool
    entity = Firm
    label = "Firm pays the FCA minimum fee as an FCA-authorised person"
    documentation = (
        "Whether the firm is an FCA-authorised person in the FCA minimum "
        "fee block A.0, and so pays the FCA's £2,200 minimum fee (FEES 4 "
        "Annex 2A Part 2(a)). A firm in fee block CC2 pays the same amount "
        "as its CC2 flat fee through firm_fca_fee_block_cc2, and a "
        "PRA-authorised firm pays £1,100 through firm_is_pra_authorised. "
        "Defaults to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
