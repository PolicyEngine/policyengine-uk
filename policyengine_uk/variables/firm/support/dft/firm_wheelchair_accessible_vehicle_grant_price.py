from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wheelchair_accessible_vehicle_grant_price(Variable):
    value_type = float
    entity = Firm
    label = "Average price of zero-emission wheelchair accessible vehicles bought"
    documentation = "Average recommended retail price, VAT included and conversion excluded, of the vehicles in firm_wheelchair_accessible_vehicle_grant_vehicles. It is used both for the price limit and as the price the grant share applies to. Read by firm_wheelchair_accessible_vehicle_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/wheelchair-accessible-vehicles"
    )
