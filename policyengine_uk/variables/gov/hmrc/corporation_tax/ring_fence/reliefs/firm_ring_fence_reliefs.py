from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_reliefs(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence allowances not in supplied profits"
    documentation = (
        "Capital allowances of the ring fence trade that the model works out "
        "and that are not already in firm_ring_fence_profits: the "
        "decommissioning special allowance and the first-year allowance on "
        "ring fence plant. They come off ring fence profits before R&D relief "
        "and financing costs are taken into account, so they reduce the base "
        "of both corporation tax and the supplementary charge."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/164",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45F",
    )
    adds = [
        "firm_ring_fence_decommissioning_allowance",
        "firm_ring_fence_first_year_allowance",
    ]
