from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import reliefs_against_total_profits


class firm_losses_used(Variable):
    value_type = float
    entity = Firm
    label = "Firm losses brought forward used"
    documentation = (
        "Carried-forward losses set against the year's profits, up to the "
        "deductions allowance plus 50% of profits above it. Losses are treated "
        "as one pool against total profits; the separate trading and "
        "non-trading caps are not distinguished. Profits are taken after "
        "qualifying charitable donations (firm_charitable_donations_relief) "
        "and Part 5 group relief (firm_group_relief), which both reduce the "
        "profits the restriction is measured on (s.269ZF(3) step 2). The "
        "company is taken to claim losses only against what those leave, a "
        "claim for part of the loss under s.45A, or s.45(4A) for a loss from "
        "before April 2017. Before 1 April 2017 the law set losses first; the "
        "model's order then moves the split with donations, not taxable "
        "profits."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZD",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZFA",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZR",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return reliefs_against_total_profits(firm, period, parameters, profits)[1]
