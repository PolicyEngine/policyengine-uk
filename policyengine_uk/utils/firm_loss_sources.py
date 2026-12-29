"""A firm's trading loss and UK property business loss of the year.

A trading loss can be carried back (CTA 2010 s.37) and a UK property business
loss cannot (s.62). A land remediation tax credit needs a loss in the trade or
UK property business that obtained the deduction (CTA 2009 s.1152). Any other
deficit, such as a non-trading loan relationship deficit, is neither loss.
"""

import numpy as np
from policyengine_core.model_api import max_


def property_land_remediation_deduction(firm, period, parameters):
    """The land remediation additional deduction of the UK property business."""
    rate = parameters(
        period
    ).gov.hmrc.corporation_tax.reliefs.land_remediation.additional_deduction_rate
    spend = firm("firm_land_remediation_expenditure_property_business", period)
    return rate * max_(spend, 0)


def _property_result_and_other_profits(firm, period, parameters):
    """The UK property business result after its additional deduction, and the
    rest of the non-trading profits (negative for a deficit)."""
    property_profit = firm("firm_uk_property_business_profit", period)
    property_result = property_profit - property_land_remediation_deduction(
        firm, period, parameters
    )
    other = firm("firm_non_trading_profits", period) - property_profit
    return property_result, other


def profits_relieving_trading_loss(firm, period, parameters):
    """This year's non-trading profits that relieve a trading loss first.

    A property loss comes off the other profits before the trading loss does,
    because its relief is automatic (CTA 2010 s.62(3)), so each pound of profit
    relieves one loss. The function does not read profits before losses.
    """
    property_result, other = _property_result_and_other_profits(
        firm, period, parameters
    )
    property_loss = max_(-property_result, 0)
    return max_(property_result, 0) + max_(max_(other, 0) - property_loss, 0)


def _trading_result(firm, period, parameters):
    """Trading profit after every deduction of the trade, negative for a loss.

    In double precision, so that taking the non-trading profits back out of
    the total leaves no rounding.
    """
    return (
        firm("firm_profits_before_losses", period).astype(np.float64)
        - firm("firm_non_trading_profits", period)
        + property_land_remediation_deduction(firm, period, parameters)
    )


def unrelieved_trading_loss(firm, period, parameters):
    """Trading loss left after the same year's other profits (s.37(3)(a))."""
    loss = max_(-_trading_result(firm, period, parameters), 0)
    return max_(loss - profits_relieving_trading_loss(firm, period, parameters), 0)


def unrelieved_property_loss(firm, period, parameters):
    """UK property business loss left after the same year's other profits
    (s.62(3))."""
    property_result, other = _property_result_and_other_profits(
        firm, period, parameters
    )
    trading_profit = max_(_trading_result(firm, period, parameters), 0)
    return max_(max_(-property_result, 0) - trading_profit - max_(other, 0), 0)
