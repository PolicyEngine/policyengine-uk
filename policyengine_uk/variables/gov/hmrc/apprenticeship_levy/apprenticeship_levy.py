from policyengine_uk.model_api import *


class apprenticeship_levy(Variable):
    value_type = float
    entity = Firm
    label = "Apprenticeship levy"
    documentation = (
        "The relevant percentage of the firm's pay bill, less its levy "
        "allowance, floored at zero (Finance Act 2016 s.99). The pay bill is "
        "all earnings on which the firm incurs secondary Class 1 liabilities, "
        "including earnings below the secondary threshold (s.100(3)) and "
        "earnings zero-rated at £0 (s.100(6)). The model takes the pay bill "
        "as firm_paybill plus deemed direct payments under the off-payroll "
        "working rules (firm_off_payroll_levy_earnings). As a modelling "
        "assumption, not part of s.100, it also adds firm_minimum_wage_cost, "
        "the pay a firm with low-paid inputs would need to add to comply with "
        "the minimum wage, so that the levy moves with employer National "
        "Insurance in a minimum wage reform. The statute counts only earnings "
        "paid; with the low-paid inputs at their default of 0 the two are the "
        "same. A member of a company unit of connected companies receives "
        "its allocated share of one allowance (s.101)."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        dict(
            title="Finance Act 2016 s.99",
            href="https://www.legislation.gov.uk/ukpga/2016/24/section/99",
        ),
        dict(
            title="Finance Act 2016 s.100(2), (3) and (6)",
            href="https://www.legislation.gov.uk/ukpga/2016/24/section/100",
        ),
        dict(
            title="Finance Act 2016 s.101",
            href="https://www.legislation.gov.uk/ukpga/2016/24/section/101",
        ),
    ]

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.apprenticeship_levy
        paybill = firm("firm_paybill_after_minimum_wage", period) + firm(
            "firm_off_payroll_levy_earnings", period
        )
        share = firm("firm_apprenticeship_levy_allowance_share", period)
        return max_(p.rate * paybill - p.allowance * share, 0)
