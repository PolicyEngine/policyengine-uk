from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_profits_before_patent_box(Variable):
    value_type = float
    entity = Firm
    label = "Firm profits before the Patent Box deduction"
    documentation = (
        "Taxable trading profit less capital allowances and the R&D and "
        "theatre, orchestra or museums additional deductions, plus the "
        "taxable R&D, Audio-Visual and Video Games expenditure credits and "
        "non-trading profits, before the Patent Box deduction. Negative when "
        "the ordinary loss (the part not attributable to the cultural "
        "deduction) is more than the firm's other profits. Loss attributable to the theatre, "
        "orchestra or museums additional deduction "
        "(firm_cultural_surrenderable_loss) is added back: it cannot be set "
        "against other profits (CTA 2009 s.1217MB(3), s.1217SB(3), "
        "s.1218ZDB(3)), and the model takes the year to be the completion "
        "period, when the rest of the loss can be. Leaves out ring fence profits, "
        "and R&D relief that belongs to them (firm_rd_relief_in_ring_fence). "
        "With the corporation tax feedback on "
        "(gov.contrib.policyengine.firm_feedback.corporation_tax), less the "
        "reform's change in deductible costs that falls on profits "
        "(firm_deductible_cost_change)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/4",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217MB",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1217SB",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1218ZDB",
    )

    def formula(firm, period, parameters):
        in_ring_fence = firm("firm_rd_relief_in_ring_fence", period)
        credit = where(in_ring_fence, 0, firm("firm_rd_expenditure_credit", period))
        deduction = where(
            in_ring_fence, 0, firm("firm_rd_additional_deduction", period)
        )
        additions = (
            firm("firm_taxable_trading_profit", period)
            + credit
            + firm("firm_creative_expenditure_credit", period)
            + firm("firm_non_trading_profits", period)
            + firm("firm_cultural_surrenderable_loss", period)
        )
        profits = additions - (
            firm("firm_capital_allowances", period)
            + deduction
            + firm("firm_cultural_additional_deduction", period)
            + firm("firm_land_remediation_additional_deduction", period)
        )
        feedback = parameters(period).gov.contrib.policyengine.firm_feedback
        if feedback.corporation_tax:
            profits = profits - firm("firm_deductible_cost_change", period)
        return profits
