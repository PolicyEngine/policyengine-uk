from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_mersey_gateway_tolls(Variable):
    value_type = float
    entity = Firm
    label = "Mersey Gateway and Silver Jubilee Bridge tolls"
    documentation = (
        "Tolls a firm pays to cross the Mersey Gateway and Silver Jubilee "
        "bridges between Runcorn and Widnes (Halton Borough Council, collected "
        "by Merseyflow; England), by vehicle class. Amount supplied by the "
        "firm; not a computed rule: the per-crossing tolls are shown only by a "
        "calculator or in a PDF on the Merseyflow site and could not be read in "
        "HTML. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    hidden_input = True
    default_value = 0
