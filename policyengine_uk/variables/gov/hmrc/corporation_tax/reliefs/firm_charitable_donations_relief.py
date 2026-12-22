from policyengine_uk.model_api import *


class firm_charitable_donations_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm qualifying charitable donations relief"
    documentation = (
        "Qualifying charitable donations deducted from the company's total "
        "profits (CTA 2010 s.189), up to the profits left, so the deduction "
        "never creates a loss (s.189(3)). The law deducts them after every "
        "other relief except group relief and group relief for "
        "carried-forward losses (s.189(2)); the CT600 lists them after "
        "losses and before group relief (boxes 305 and 310). The model "
        "deducts them last, from the profits outside the ring fence "
        "(firm_profits_before_losses) less Part 5 group relief, losses "
        "brought forward and Part 5A group relief, so the existing loss and "
        "group relief figures do not move. That is the same as the law "
        "unless those reliefs and the donations together exceed the "
        "profits; then the model gives the group relief claimed priority "
        "over the donations. The donations are not taken to reduce the "
        "qualifying profits for the carried-forward loss restriction "
        "(s.269ZF(3) step 2): s.269ZF does not name them, either as a "
        "deduction or an exclusion. Tonnage tax profits are added after "
        "the donations and are not reduced by them (Finance Act 2000 "
        "Schedule 22 paragraph 3). An excess cannot be carried forward, "
        "except by a company with investment business as management "
        "expenses, and the surrender of excess donations as group relief "
        "(s.99(1)(d)) is not modelled."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/189",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/137",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZF",
    )

    def formula(firm, period, parameters):
        donations = max_(firm("firm_charitable_donations", period), 0)
        profits_left = firm("firm_profits_before_losses", period) - add(
            firm,
            period,
            [
                "firm_group_relief",
                "firm_losses_used",
                "firm_group_relief_for_carried_forward_losses",
            ],
        )
        return min_(donations, max_(profits_left, 0))
