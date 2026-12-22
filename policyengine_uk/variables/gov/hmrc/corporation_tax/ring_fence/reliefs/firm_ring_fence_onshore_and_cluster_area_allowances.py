from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_onshore_and_cluster_area_allowances(Variable):
    value_type = float
    entity = Firm
    label = "Firm activated onshore and cluster area allowances"
    documentation = (
        "Onshore and cluster area allowances activated in the year. Like the "
        "investment allowance, they reduce adjusted ring fence profits, not "
        "below nil, and so the supplementary charge, but not corporation tax "
        "on ring fence profits."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356D",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JG",
    )
    adds = [
        "firm_ring_fence_onshore_allowance",
        "firm_ring_fence_cluster_area_allowance",
    ]
