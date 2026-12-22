from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_activated_allowance_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence activated investment allowance brought forward"
    documentation = (
        "Investment allowance already activated in earlier years but not used, "
        "because it was more than the adjusted ring fence profits. It reduces "
        "this year's supplementary charge with no income limit. Leave out the "
        "onshore and cluster area allowances, which the model works out "
        "(firm_ring_fence_onshore_and_cluster_area_allowances). "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/332EA",)
