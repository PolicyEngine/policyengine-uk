from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import donations_relief


class firm_charitable_donations_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying charitable donations relief"
    documentation = (
        "Qualifying charitable donations deducted from the company's total "
        "profits (CTA 2010 s.189), up to those profits, so the deduction "
        "never creates a loss (s.189(3)). They are deducted before group "
        "relief and group relief for carried-forward losses (s.189(2)), and "
        "they reduce the qualifying profits for the carried-forward loss "
        "restriction (s.269ZF(3) step 2 and s.269ZFA). The law deducts "
        "carried-forward losses first; the model takes the company to claim "
        "them only against the profits left after the donations, as s.45A "
        "allows, so losses never displace donations, whose excess cannot be "
        "carried forward. Before 1 April 2017 no part claim could be made "
        "(s.45(4B)): losses came first, against the profits of their own "
        "source, then donations, then group relief. The model keeps its order "
        "in those years, so this relief and firm_group_relief can be too high "
        "and firm_losses_used too low; a user who needs those years right can "
        "enter the three amounts the law gives directly. "
        "The profits are those outside the ring fence "
        "(firm_profits_before_losses). Tonnage tax profits are added after "
        "the donations and are not reduced by them (Finance Act 2000 "
        "Schedule 22 paragraph 3). Not modelled: the carry-forward of an "
        "excess by a company with investment business as management "
        "expenses, and the surrender of excess donations as group relief "
        "(s.99(1)(d))."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/189",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45A",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZF",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZFA",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return donations_relief(firm, period, profits)
