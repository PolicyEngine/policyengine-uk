from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_taxable_profit import (
    profits_after_losses_and_group_relief,
)


class firm_taxable_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm taxable total profits"
    documentation = (
        "Profits chargeable to corporation tax: total profits less Part 5 "
        "group relief, then carried-forward losses, then Part 5A group "
        "relief for carried-forward losses (CTA 2010 s.137(4)-(5)), and any "
        "ring fence losses claimed against them. Ring "
        "fence profits are then added, as those deductions cannot reduce them."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/4"

    def formula(firm, period, parameters):
        return profits_after_losses_and_group_relief(firm, period) + firm(
            "firm_ring_fence_chargeable_profits", period
        )
