from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_itchen_bridge_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Itchen Bridge tolls"
    documentation = (
        "Tolls a firm pays to cross the Itchen Bridge in Southampton "
        "(Southampton City Council, under its toll order; England). Amount "
        "supplied by the firm; not a computed rule: the council's toll pages "
        "return no readable text. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    hidden_input = True
    default_value = 0
