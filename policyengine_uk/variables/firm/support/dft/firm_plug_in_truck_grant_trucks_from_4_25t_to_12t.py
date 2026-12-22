from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_truck_grant_trucks_from_4_25t_to_12t(Variable):
    value_type = int
    entity = Firm
    label = "Eligible new zero-emission trucks bought, 4,250kg to 12 tonnes"
    documentation = "Number of new zero-emission trucks of 4,250kg to 12 tonnes gross vehicle weight, eligible for the plug-in truck grant, that the firm bought in the year. Read by firm_plug_in_truck_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/plug-in-vehicle-grants/trucks"
