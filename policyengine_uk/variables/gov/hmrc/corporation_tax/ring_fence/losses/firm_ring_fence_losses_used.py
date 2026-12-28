from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_losses_used(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence losses brought forward used against ring fence profits"
    documentation = (
        "Ring fence losses brought forward set against the year's ring "
        "fence profits after R&D relief, up to those profits. The relief is "
        "automatic. It is outside the 50% restriction and does not use the "
        "deductions allowance (sections 269ZB(3)(b) and 304(7)). Losses "
        "from before April 2017 and decommissioning losses do not use up "
        "the maximum for other profits either: that is a reading of section "
        "269ZD(2)(b)(i), as section 304(7) names only section 269ZB. Not "
        "modelled: a claim to use less of a loss from before April 2017 or "
        "a decommissioning loss (sections 45(4A) and 45B(5); for its effect "
        "supply a smaller balance, add the amount given up to "
        "firm_ring_fence_supplement_pool_reductions and claim no group "
        "relief for carried-forward losses, which section 188CD(c) and (d) "
        "then bars), and relief against profits of related activities "
        "outside the ring fence (section 304(5))."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZB",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303D",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/304",
    )

    def formula(firm, period, parameters):
        losses = max_(firm("firm_ring_fence_losses_brought_forward", period), 0)
        profits = max_(firm("firm_ring_fence_profits_after_rd_relief", period), 0)
        return min_(losses, profits)
