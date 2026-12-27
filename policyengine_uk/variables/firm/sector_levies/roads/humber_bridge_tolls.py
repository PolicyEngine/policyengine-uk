from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_humber_bridge_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Humber Bridge tolls"
    documentation = (
        "Tolls a firm pays to cross the Humber Bridge (Humber Bridge Board; "
        "England). Amount supplied by the firm; not a computed rule: the "
        "Board's site refused automated reading, and the latest toll order on "
        "legislation.gov.uk (SI 2011/1516) may not show the tolls charged in "
        "2026. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    hidden_input = True
    default_value = 0
