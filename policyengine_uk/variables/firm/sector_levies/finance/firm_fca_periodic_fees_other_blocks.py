from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_periodic_fees_other_blocks(Variable):
    value_type = float
    entity = Firm
    label = "FCA periodic fees in fee blocks the model does not compute"
    documentation = (
        "FCA periodic fees for fee blocks and adjustments the model does "
        "not compute (A.5, A.6, A.9, A.10, A.14, A.18, A.19, A.21 to A.26, "
        "B, CMC, the AP.0 fee on those blocks, the A.1 dormant asset fund "
        "and A.3 UK ISPV flat fees), less class 1(A) and 1(B) discounts and "
        "the difference for a community finance organisation minimum. It "
        "may be negative; the FCA periodic fees total is not below 0. "
        "Amount supplied by the firm; not a computed rule. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
