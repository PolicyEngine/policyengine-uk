from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_landlord_chargepoint_sockets(Variable):
    value_type = int
    entity = Firm
    label = "Landlord chargepoint grant sockets installed"
    documentation = "Number of chargepoint sockets the firm, as a residential landlord, installed in the year at let residential property in the UK under the landlord chargepoint grant (not new builds or holiday lets). Read by firm_landlord_chargepoint_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/electric-vehicle-chargepoint-grant-landlords"
