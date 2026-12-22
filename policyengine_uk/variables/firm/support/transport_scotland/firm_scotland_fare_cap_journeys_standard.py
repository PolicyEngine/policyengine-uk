from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_fare_cap_journeys_standard(Variable):
    value_type = float
    entity = Firm
    label = "Capped single journeys under the Scottish fare cap, standard"
    documentation = "Number of single journeys on the firm's participating services in Strathclyde, Highland, Moray, Argyll and Bute (outside Helensburgh and Lomond), and on Shetland services not run by the council in the year whose normal fare was above the £2 cap. Read by firm_scotland_bus_fare_cap_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.transport.gov.scot/public-transport/buses/2-bus-fare-cap/"
