from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mib_levy_amount(Variable):
    value_type = float
    entity = Firm
    label = "Motor Insurers' Bureau levy notified to the firm"
    documentation = (
        "The insurer's Motor Insurers' Bureau levy for the year, as notified "
        "by the MIB. Amount supplied by the firm; not a computed rule. "
        "Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = "https://www.mib.org.uk/about-mib/"
