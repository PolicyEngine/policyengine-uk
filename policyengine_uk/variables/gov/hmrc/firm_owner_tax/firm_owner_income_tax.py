from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_owner_tax import owner_income_tax


class firm_owner_income_tax(Variable):
    value_type = float
    entity = Firm
    label = (
        "Income tax on the owners' trading profit, if this profit were the "
        "owner's only income"
    )
    documentation = (
        "Illustrative. Each owner's income tax on firm_owner_trading_profit "
        "as their only income, times the number of owners: the personal "
        "allowance, tapered above the income limit, and the UK rates, or the "
        "Scottish rates where firm_region is Scotland. The household side, "
        "through the owner's self_employment_income, is the source of truth. "
        "Never part of firm_tax, firm_only_tax or firm incidence."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2007/3/section/35",
        "https://www.legislation.gov.uk/ukpga/2007/3/section/10",
    )

    def formula(firm, period, parameters):
        hmrc = parameters(period).gov.hmrc
        region = firm("firm_region", period)
        in_scotland = region == region.possible_values.SCOTLAND
        profit = firm("firm_owner_trading_profit", period)
        owners = firm("firm_owners", period)
        return owner_income_tax(profit, in_scotland, hmrc) * owners
