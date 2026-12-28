import numpy as np

from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_loss_reliefs import (
    earlier_year_tax,
    terminal_loss_set_against_earlier_years,
)


class firm_terminal_loss_carry_back_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm corporation tax repaid on a terminal loss carried back"
    documentation = (
        "Corporation tax of the second and third years before the loss-making "
        "year repaid because the company ceased its trade and carries its "
        "terminal loss back to them (CTA 2010 s.39): for each year, tax on "
        "the supplied profits less tax on those profits after the loss, at "
        "that year's rates, limits and marginal relief fraction. The year "
        "before is in firm_trading_loss_carry_back_repayment. The earlier "
        "years are taken to have the same number of associated companies and "
        "small profits rate exclusion as this year, and no exempt "
        "distributions. The repayment reduces the earlier years' liability, "
        "not this year's corporation_tax. Section 41, which denies the relief "
        "in some transfers of a trade, is left to firm_ceased_trade."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/39",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/41",
    )

    def formula(firm, period, parameters):
        two_years, three_years = terminal_loss_set_against_earlier_years(firm, period)
        repayment = np.zeros(firm.count)
        for years_before, profits_available, loss in (
            (2, "firm_terminal_carry_back_profits_available_2_years_before", two_years),
            (
                3,
                "firm_terminal_carry_back_profits_available_3_years_before",
                three_years,
            ),
        ):
            if not (loss > 0).any():
                continue
            profits = max_(firm(profits_available, period), 0)
            before = earlier_year_tax(firm, period, parameters, profits, years_before)
            after = earlier_year_tax(
                firm, period, parameters, profits - loss, years_before
            )
            repayment = repayment + max_(before - after, 0)
        return repayment
