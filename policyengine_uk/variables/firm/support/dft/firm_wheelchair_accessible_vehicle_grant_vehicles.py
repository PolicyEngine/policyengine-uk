from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_wheelchair_accessible_vehicle_grant_vehicles(Variable):
    value_type = int
    entity = Firm
    label = "New zero-emission wheelchair accessible vehicles bought by the firm"
    documentation = "Number of new converted M1 zero-emission wheelchair accessible vehicles, otherwise eligible for the plug-in grant, that the firm bought in the year. Read by firm_wheelchair_accessible_vehicle_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = (
        "https://www.gov.uk/plug-in-vehicle-grants/wheelchair-accessible-vehicles"
    )
