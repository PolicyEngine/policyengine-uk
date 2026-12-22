from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mersey_tunnels_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Tunnels tolls"
    documentation = (
        "Tolls a firm pays for the Queensway and Kingsway Mersey Tunnels "
        "(Liverpool City Region Combined Authority, Mersey Tunnels Act 2004; "
        "England). Amount supplied by the firm; not a computed rule: the "
        "Merseytravel tolls page refused automated reading, so the tolls could "
        "not be confirmed. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    hidden_input = True
    default_value = 0
