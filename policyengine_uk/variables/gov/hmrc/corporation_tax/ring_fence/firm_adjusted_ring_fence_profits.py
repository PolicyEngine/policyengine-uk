from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_adjusted_ring_fence_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm adjusted ring fence profits"
    documentation = (
        "Ring fence profits after R&D relief with no deduction for financing "
        "costs, less ring fence losses brought forward worked out on the same "
        "basis (firm_ring_fence_losses_brought_forward less its financing "
        "costs), not below nil, before the investment allowance: the base of "
        "the supplementary charge."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/331",
    )

    def formula(firm, period, parameters):
        profits = max_(
            firm("firm_ring_fence_profits_after_rd_relief", period)
            + firm("firm_ring_fence_financing_costs", period),
            0,
        )
        # s.330(3): the losses too leave financing costs out. The balance is
        # an amount of its own, since other years' profits used it differently.
        losses = max_(
            firm("firm_ring_fence_losses_brought_forward", period)
            - firm("firm_ring_fence_losses_brought_forward_financing_costs", period),
            0,
        )
        return max_(profits - losses, 0)
