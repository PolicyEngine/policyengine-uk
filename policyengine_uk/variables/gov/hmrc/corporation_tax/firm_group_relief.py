from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import reliefs_against_total_profits


class firm_group_relief(Variable):
    value_type = float
    entity = Firm
    label = "Firm group relief"
    documentation = (
        "Group relief deducted from the firm's total profits under CTA 2010 "
        "Part 5: firm_group_relief_claimed, floored at zero and capped at "
        "the firm's total profits after qualifying charitable donations "
        "(s.138(b), s.140(7) and s.189(2)), less this year's ring fence loss, "
        "which s.137(6) assumes the company has set against them whether or "
        "not it has claimed to. It is deducted "
        "after all other deductions except carried-forward losses and Part "
        "5A relief (s.137(4)-(5)), so it also reduces the profits against "
        "which carried-forward losses are restricted (s.269ZFA). Before 1 "
        "April 2017 the law set carried-forward losses first, against the "
        "profits of their own source, then donations, then group relief; the "
        "model keeps its order in those years, so group relief can be too "
        "high and firm_losses_used too low (see firm_losses_used). Consortium "
        "limits, overlapping periods and the surrenderer's matching "
        "surrender are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/137",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/138",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/140",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/269ZFA",
    )

    def formula(firm, period, parameters):
        profits = firm("firm_profits_before_losses", period)
        return reliefs_against_total_profits(firm, period, parameters, profits)[0]
