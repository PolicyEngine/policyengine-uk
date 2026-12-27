from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_fare_cap_journeys_orkney_western_isles(Variable):
    value_type = float
    entity = Firm
    label = "Capped single journeys under the Scottish fare cap, orkney_western_isles"
    documentation = "Number of single journeys on the firm's participating services in Orkney and the Western Isles in the year whose normal fare was above the £2 cap. Read by firm_scotland_bus_fare_cap_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.transport.gov.scot/public-transport/buses/2-bus-fare-cap/"
