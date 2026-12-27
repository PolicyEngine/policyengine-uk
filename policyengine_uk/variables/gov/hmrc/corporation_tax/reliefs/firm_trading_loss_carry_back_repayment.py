import numpy as np

from policyengine_uk.model_api import *


def _earlier_year_tax(firm, period, parameters, profits):
    """Corporation tax on ``profits`` at the previous year's rates and limits."""
    # Read inside the financial year, which starts on 1 April: parameters
    # before 2015 are not annualised, so 1 January 2014 has no value.
    earlier_year = period.last_year.start.year
    p = parameters(f"{earlier_year}-04-30").gov.hmrc.corporation_tax
    main_rate_tax = p.main_rate * profits
    if not p.small_profits_rate_applies:
        return main_rate_tax
    associates = firm("firm_n_associated_companies", period)
    lower = p.marginal_relief.lower_limit / (1 + associates)
    upper = p.marginal_relief.upper_limit / (1 + associates)
    marginal_relief = p.marginal_relief.fraction * max_(upper - profits, 0)
    excluded = firm("firm_small_profits_rate_excluded", period)
    return where(
        excluded,
        main_rate_tax,
        where(
            profits <= lower,
            p.small_profits_rate * profits,
            main_rate_tax - marginal_relief,
        ),
    )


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
        before = _earlier_year_tax(firm, period, parameters, profits)
        after = _earlier_year_tax(firm, period, parameters, profits - carried_back)
        return max_(before - after, 0)
