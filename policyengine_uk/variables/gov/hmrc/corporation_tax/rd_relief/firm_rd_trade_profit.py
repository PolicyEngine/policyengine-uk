from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rd_trade_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm profit of the trade with the R&D, before R&D relief"
    documentation = (
        "Trading profit less capital allowances, plus any Audio-Visual or "
        "Video Games Expenditure Credit and less any theatre, orchestra or "
        "museums additional deduction (the model takes the firm to have one "
        "trade), or supplied ring fence "
        "profits where the R&D belongs to the ring fence trade, before the "
        "R&D expenditure credit and the SME additional deduction. Negative "
        "for a loss, which is one of the conditions for SME relief from "
        "April 2024. Ring fence profits include gains, so a gain larger than "
        "the trading loss hides it."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1044"

    def formula(firm, period, parameters):
        # One trade per firm: a creative expenditure credit is a receipt of
        # the trade (CTA 2009 s.1179CB) and the cultural deduction comes off
        # its profits.
        ordinary = (
            firm("firm_taxable_trading_profit", period)
            - firm("firm_capital_allowances", period)
            + firm("firm_creative_expenditure_credit", period)
            - firm("firm_cultural_additional_deduction", period)
        )
        return where(
            firm("firm_rd_relief_in_ring_fence", period),
            firm("firm_ring_fence_profits", period),
            ordinary,
        )
