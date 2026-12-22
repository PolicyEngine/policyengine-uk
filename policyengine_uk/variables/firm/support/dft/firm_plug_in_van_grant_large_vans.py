from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_van_grant_large_vans(Variable):
    value_type = int
    entity = Firm
    label = "Eligible new zero-emission vans bought, large"
    documentation = "Number of new zero-emission vans of 2,500kg to 4,250kg gross vehicle weight, eligible for the plug-in van grant, that the firm bought in the year. Read by firm_plug_in_van_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/plug-in-vehicle-grants/vans"
