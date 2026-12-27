from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bsog_low_carbon_bus_km(Variable):
    value_type = float
    entity = Firm
    label = "Kilometres run by certified low carbon emission buses"
    documentation = "Kilometres the firm's certified low carbon emission buses ran in the year on BSOG-eligible services. Read by firm_bsog_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/bus-service-operators-grant-guidance-for-commercial-transport-operators/bus-service-operators-grant-guidance-for-commercial-transport-operators"
