from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_van_grant_small_vans(Variable):
    value_type = int
    entity = Firm
    label = "Eligible new zero-emission vans bought, small"
    documentation = "Number of new zero-emission vans of under 2,500kg gross vehicle weight, eligible for the plug-in van grant, that the firm bought in the year. Read by firm_plug_in_van_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/plug-in-vehicle-grants/vans"
