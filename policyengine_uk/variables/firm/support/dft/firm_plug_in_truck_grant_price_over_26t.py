from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_truck_grant_price_over_26t(Variable):
    value_type = float
    entity = Firm
    label = "Average upfront cost of eligible zero-emission trucks, over 26 tonnes"
    documentation = "Average upfront cost, before the grant, of the trucks in firm_plug_in_truck_grant_trucks_over_26t. Read by firm_plug_in_truck_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/plug-in-vehicle-grants/trucks"
