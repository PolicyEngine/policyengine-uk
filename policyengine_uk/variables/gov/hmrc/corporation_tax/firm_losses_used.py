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
        "before April 2017. Before 1 April 2017 the law set losses first, "
        "without a claim, against the profits of their own source: a trade "
        "loss against the profits of the trade (s.45(4) as enacted), a loan "
        "relationship deficit against non-trading profits (CTA 2009 s.457 as "
        "enacted). Donations came next and group relief last. The losses "
        "supplied are one pool with no source, so the model keeps its order "
        "in those years, and this figure can be too low and the donation "
        "deduction and group relief too high. For example, with trading "
        "profits of 100,000, trade losses of 80,000, donations of 30,000 and "
        "group relief claimed of 50,000 it gives 20,000, 30,000 and 50,000, "
        "where the law gives 80,000, 20,000 and 0. The year's corporation "
        "tax is the same unless a ring fence loss limits the group relief, "
        "but the losses left to carry forward and the relief left for other "
        "group members are not. A user who needs those years right can enter "
        "firm_losses_used, firm_charitable_donations_relief and "
        "firm_group_relief directly."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZD",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZFA",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZR",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45/enacted",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/457/enacted",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return reliefs_against_total_profits(firm, period, parameters, profits)[1]
