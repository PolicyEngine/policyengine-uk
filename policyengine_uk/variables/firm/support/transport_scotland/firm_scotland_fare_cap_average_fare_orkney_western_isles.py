from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_fare_cap_average_fare_orkney_western_isles(Variable):
    value_type = float
    entity = Firm
    label = "Average normal fare of capped journeys under the Scottish fare cap, orkney_western_isles"
    documentation = "Average normal (uncapped) single fare of the journeys in firm_scotland_fare_cap_journeys_orkney_western_isles. Count only journeys whose normal fare is above the cap, or the average understates the gap. Read by firm_scotland_bus_fare_cap_income. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.transport.gov.scot/public-transport/buses/2-bus-fare-cap/"
