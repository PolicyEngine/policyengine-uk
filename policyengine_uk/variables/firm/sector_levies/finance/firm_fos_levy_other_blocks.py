from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fos_levy_other_blocks(Variable):
    value_type = float
    entity = Firm
    label = "FOS general levy in industry blocks the model does not compute"
    documentation = (
        "FOS general levy for industry blocks the model does not compute "
        "(3, 5 to 18 and 21 to 28). Amount supplied by the firm; not a "
        "computed rule. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees5/fees5s10",)
