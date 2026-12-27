from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_plus_km(Variable):
    value_type = float
    entity = Firm
    label = "Kilometres run on BSOG+ eligible services"
    documentation = "Eligible kilometres the firm ran in the year on commercial services under the Bus Service Operators Grant Plus, by any power source. Read by firm_bsog_plus_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-plus/how-the-bus-service-operators-grant-plus-bsog-works"
