from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landlord_chargepoint_cost(Variable):
    value_type = float
    entity = Firm
    label = "Landlord chargepoint grant installation cost"
    documentation = "Cost of buying and installing the sockets in firm_landlord_chargepoint_sockets. Read by firm_landlord_chargepoint_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/electric-vehicle-chargepoint-grant-landlords"
