from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_smartcard_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of BSOG fuel used by vehicles with smartcard systems"
    documentation = "Share, from 0 to 1, of the fuel in the firm's BSOG claim used by vehicles with operational smartcard systems. Read by firm_bsog_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-guidance-for-commercial-transport-operators/bus-service-operators-grant-guidance-for-commercial-transport-operators"
