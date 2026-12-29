from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_cluster_area_unactivated_allowance_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence cluster area unactivated allowance brought forward"
    documentation = (
        "Cluster area allowance from earlier years not yet activated by income "
        "from the cluster area. firm_ring_fence_cluster_area_relevant_income "
        "limits its use. Activated cluster area allowance brought forward goes "
        "in firm_ring_fence_activated_allowance_brought_forward. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/356JHB",)
