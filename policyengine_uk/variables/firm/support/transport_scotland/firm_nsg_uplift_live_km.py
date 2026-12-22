from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nsg_uplift_live_km(Variable):
    value_type = float
    entity = Firm
    label = "Live kilometres in the Network Support Grant uplift period"
    documentation = "Live kilometres, within firm_nsg_live_km, that the firm operated from 1 April to 30 June 2026 having opted in to the Network Support Grant uplift. Read by firm_network_support_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.transport.gov.scot/public-transport/buses/network-support-grant-uplift/"
