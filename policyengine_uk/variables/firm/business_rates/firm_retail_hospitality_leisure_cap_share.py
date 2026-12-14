from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_retail_hospitality_leisure_cap_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm's share of the retail, hospitality and leisure relief cash cap"
    documentation = (
        "The share of the cash cap on retail, hospitality and leisure relief "
        "in England, and on retail, leisure and hospitality relief in Wales, "
        "that the firm can use. Ratepayers with a qualifying connection, such "
        "as two subsidiaries of one parent, count as one ratepayer for the "
        "cap, so their shares should sum to at most 1. Values outside 0 to 1 "
        "are clipped. Defaults to 1, a firm with no connected ratepayer."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
    unit = "/1"
    reference = "https://www.gov.uk/guidance/business-rates-relief-202526-retail-hospitality-and-leisure-scheme"
