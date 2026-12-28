from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_losses_claimed_against_other_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence losses brought forward claimed against other profits"
    documentation = (
        "The part of firm_ring_fence_losses_brought_forward that the "
        "company claims to set against its total profits under section 303C "
        "of the Corporation Tax Act 2010, once ring fence profits are used "
        "up. Only losses of accounting periods beginning on or after 1 "
        "April 2017 that do not come from expenditure under a "
        "decommissioning relief agreement qualify, and never ring fence "
        "expenditure supplement, so leave the rest out of the claim. Not "
        "modelled: the bar on a claim where the trade became small or "
        "negligible, or where relief under section 37 was not available "
        "because the trade was abroad or not commercial (section 303C(4)). "
        "The model limits it to the losses that ring fence profits leave "
        "and to the maximum for brought-forward losses. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303C",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/321",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZD",
    )
