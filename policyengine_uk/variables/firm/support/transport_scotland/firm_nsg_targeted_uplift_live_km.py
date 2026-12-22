from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_nsg_targeted_uplift_live_km(Variable):
    value_type = float
    entity = Firm
    label = "Live kilometres qualifying for the targeted Network Support Grant uplift"
    documentation = "Live kilometres, within firm_nsg_uplift_live_km, operated in four-weekly periods when the firm's average fuel cost was above 130p a litre excluding VAT (or electricity above 32.5p a kWh). Read by firm_network_support_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.transport.gov.scot/public-transport/buses/network-support-grant-uplift/"
