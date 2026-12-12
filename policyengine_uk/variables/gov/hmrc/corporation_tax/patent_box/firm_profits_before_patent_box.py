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
        "the firm makes a loss in the year. Leaves out ring fence profits, "
        "and R&D relief that belongs to them (firm_rd_relief_in_ring_fence)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = "https://www.legislation.gov.uk/ukpga/2010/4/section/4"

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
        )
        return additions - (
            firm("firm_capital_allowances", period)
            + deduction
            + firm("firm_cultural_additional_deduction", period)
        )
