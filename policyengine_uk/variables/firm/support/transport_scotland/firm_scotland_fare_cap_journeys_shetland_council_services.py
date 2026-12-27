from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_fare_cap_journeys_shetland_council_services(Variable):
    value_type = float
    entity = Firm
    label = (
        "Capped single journeys under the Scottish fare cap, shetland_council_services"
    )
    documentation = "Number of single journeys on the firm's participating services on council-run services in Shetland in the year whose normal fare was above the £2 cap. Read by firm_scotland_bus_fare_cap_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.transport.gov.scot/public-transport/buses/2-bus-fare-cap/"
