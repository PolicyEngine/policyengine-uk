from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nsg_live_km(Variable):
    value_type = float
    entity = Firm
    label = "Live kilometres on Network Support Grant eligible services"
    documentation = "Live kilometres the firm operated in the year on local bus and section 19 or 22 community transport services eligible for the Network Support Grant in Scotland. Read by firm_network_support_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.transport.gov.scot/public-transport/buses/network-support-grant/"
    )
