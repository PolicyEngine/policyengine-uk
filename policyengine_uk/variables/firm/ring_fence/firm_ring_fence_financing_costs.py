from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_financing_costs(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence financing costs"
    documentation = (
        "How much higher firm_ring_fence_profits would be (or how much smaller "
        "the loss) with no deduction for financing costs, after working out "
        "losses and group relief again on that basis. Where "
        "firm_ring_fence_losses_brought_forward is supplied, both profits "
        "figures are before those losses, so this is the year's own financing "
        "costs, and those of earlier years go in "
        "firm_ring_fence_losses_brought_forward_financing_costs. The "
        "supplementary charge is on profits before financing costs. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/331",
    )
