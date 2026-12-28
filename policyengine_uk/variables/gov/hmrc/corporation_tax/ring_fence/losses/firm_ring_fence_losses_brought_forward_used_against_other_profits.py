from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import reliefs_against_total_profits


class firm_ring_fence_losses_brought_forward_used_against_other_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence losses brought forward used against its other profits"
    documentation = (
        "Ring fence losses brought forward that ring fence profits leave "
        "unused, set against the company's profits outside the ring fence "
        "(section 303C), up to "
        "firm_ring_fence_losses_claimed_against_other_profits. They share "
        "one maximum with the company's other losses brought forward: the "
        "deductions allowance plus 50% of the profits above it. The model "
        "uses the other losses first. None before 1 April 2017."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303C",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZD",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZFA",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return reliefs_against_total_profits(firm, period, parameters, profits)[3]
