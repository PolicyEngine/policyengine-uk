from policyengine_uk.model_api import *


class firm_owner_trading_profit(Variable):
    value_type = float
    entity = Firm
    label = "Trading profit per owner of an unincorporated firm"
    documentation = (
        "Each owner's equal share of a sole trader's or partnership's taxable "
        "trading profit less capital allowances, floored at 0. This is the "
        "trade profit the owner is charged on under ITTOIA 2005 Part 2, as in "
        "the household ni_class_4_profits_before_losses. The trading "
        "allowance and losses brought forward are left out. 0 for a company "
        "or another legal form."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2005/5/section/5",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/247",
    )

    def formula(firm, period, parameters):
        owners = firm("firm_owners", period)
        profit = max_(
            firm("firm_taxable_trading_profit", period)
            - firm("firm_capital_allowances", period),
            0,
        )
        return np.divide(
            profit,
            owners,
            out=np.zeros_like(profit, dtype=float),
            where=owners > 0,
        )
