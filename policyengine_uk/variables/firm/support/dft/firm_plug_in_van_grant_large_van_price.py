from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_plug_in_van_grant_large_van_price(Variable):
    value_type = float
    entity = Firm
    label = "Average price of eligible zero-emission vans bought, large"
    documentation = "Average purchase price, before the grant, of the vans in firm_plug_in_van_grant_large_vans. Read by firm_plug_in_van_grant_receipt. Defaults to 0."
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/plug-in-vehicle-grants/vans"
