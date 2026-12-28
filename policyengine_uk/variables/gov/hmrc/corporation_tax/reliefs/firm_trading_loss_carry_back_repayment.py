import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import earlier_year_tax


class firm_trading_loss_carry_back_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax repaid on a trading loss carried back"
    documentation = (
        "Corporation tax of the previous year repaid because a trading loss "
        "of this year is carried back to it (CTA 2010 s.37(3)(b)): tax on "
        "the earlier year's available profits less tax on those profits "
        "after the loss, both at the earlier year's rates, limits and "
        "marginal relief fraction. The earlier year is taken to have the "
        "same number of associated companies and small profits rate "
        "exclusion as this year, and no exempt distributions, so augmented "
        "profits equal taxable profits. The repayment reduces the earlier "
        "year's liability, not this year's corporation_tax. A loss of "
        "2015-16 is repaid at the rates, limits and fraction of the "
        "financial year 2014."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/18B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/24/enacted",
    )

    def formula(firm, period, parameters):
        profits = max_(firm("firm_carry_back_profits_available", period), 0)
        carried_back = firm("firm_trading_loss_carried_back", period)
        if not (carried_back > 0).any():
            return np.zeros(firm.count)
        before = earlier_year_tax(firm, period, parameters, profits)
        after = earlier_year_tax(firm, period, parameters, profits - carried_back)
        return max_(before - after, 0)
