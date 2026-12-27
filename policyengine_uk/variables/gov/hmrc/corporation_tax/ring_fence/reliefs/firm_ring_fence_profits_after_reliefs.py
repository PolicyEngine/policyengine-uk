from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_profits_after_reliefs(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence profits after modelled allowances"
    documentation = (
        "Supplied ring fence profits (firm_ring_fence_profits) less the ring "
        "fence allowances the model works out (firm_ring_fence_reliefs), "
        "before R&D relief. Negative for a loss. With those allowances at 0 it "
        "equals firm_ring_fence_profits."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/276",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/164",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45F",
    )
    adds = ["firm_ring_fence_profits"]
    subtracts = ["firm_ring_fence_reliefs"]
