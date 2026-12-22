from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fscs_levy_amount(Variable):
    value_type = float
    entity = Firm
    label = "FSCS levy invoiced to the firm"
    documentation = (
        "The firm's FSCS levy for the year across its funding classes "
        "(management expenses and compensation costs), as invoiced. Amount "
        "supplied by the firm; not a computed rule. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://www.fscs.org.uk/about-us/funding/levy-info/",)
