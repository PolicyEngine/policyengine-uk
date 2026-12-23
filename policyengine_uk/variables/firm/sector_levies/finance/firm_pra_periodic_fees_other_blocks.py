from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pra_periodic_fees_other_blocks(Variable):
    value_type = float
    entity = Firm
    label = "PRA periodic fees in fee blocks the model does not compute"
    documentation = (
        "PRA periodic fees for fee blocks and items the model does not "
        "compute (A5, A6, A10, the model maintenance fee, the Future "
        "Banking Data fee on A10 fees and the Gibraltar and non-directive "
        "modifications). Amount supplied by the firm; not a computed rule. "
        "Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://www.prarulebook.co.uk/pra-rules/fees",)
