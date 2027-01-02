"""Trading losses carried forward for Class 4, in the two parts the law makes.

Carried interest is a trade of its own from 2026-27 (ITTOIA 2005 s. 23I), so
it matters which later profits a loss can reduce:

- The part deducted from general income for Income Tax, against wages say,
  reduces the Class 4 profits "of any relevant trade" in that year and, for
  any excess, in later ones (SSCBA 1992 Sch. 2 para. 3(4)).
- The rest is carried forward against the profits of the trade that made it
  (para. 3(1)(c); ITA 2007 s. 83(3)), so it never reduces carried interest.

All a person's other trades count as one, as elsewhere in the model.
"""

import numpy as np

from policyengine_uk.utils.supplied_inputs import (
    supplied_input,
    supplied_input_periods,
)

BROUGHT_FORWARD = "ni_class_4_losses_brought_forward"
LOSS_INPUTS = ("trading_loss", "ni_class_4_trading_loss", BROUGHT_FORWARD)


def _has_carried_interest(person, period) -> bool:
    return bool(np.any(person("carried_interest_profits", period) > 0))


def _use_losses(person, period, total, for_any_trade):
    """The year's relief, and what is left of the losses that reduce any trade.

    ``total`` is the balance brought forward and ``for_any_trade`` the part of
    it already deducted for Income Tax. Without carried interest the two parts
    reduce the same profits, so only the total counts.
    """
    own = person("ni_class_4_trading_loss", period)
    profits = person("ni_class_4_profits_before_losses", period)
    pooled = np.minimum(own + total, profits)
    if for_any_trade is None:
        return pooled, None
    carried = person("carried_interest_profits", period)
    others = np.maximum(profits - carried, 0)
    deducted = person("trade_loss_relief_against_general_income", period)
    own_deducted = np.clip(deducted, 0, np.maximum(own, 0))
    # First, losses carried forward against their own trade (ITA 2007 s. 83(4)).
    same_trade = np.minimum(total - for_any_trade, others)
    # Then what was deducted for Income Tax, against any trade: carried interest
    # first, as other losses can reduce the rest.
    available = for_any_trade + own_deducted
    any_trade = np.minimum(available, profits - same_trade)
    others_left = others - same_trade - np.maximum(any_trade - carried, 0)
    # Last, the rest of the year's own loss, against the trade that made it.
    own_rest = np.minimum(own - own_deducted, np.maximum(others_left, 0))
    relief = np.where(carried > 0, same_trade + any_trade + own_rest, pooled)
    return relief, available - any_trade


def _opening_balance(person, period, split):
    """The losses brought into ``period``, and the part of them that reduces
    any trade (None unless ``split``).

    Only supplied values count. The engine also stores values it fills in (an
    input carried into a later year, or a cached calculation), and whether
    those exist depends on what was calculated first.
    """
    total = person.empty_array()
    for_any_trade = person.empty_array() if split else None
    # Run the carry-forward year by year from the first year a loss is supplied
    # for: each year's losses are deducted from that year's profits and the
    # rest carried to the next (ITA 2007 s. 84). A loop rather than a formula on
    # the previous year, which the engine would cut off as a spiral after ten
    # years.
    for year in _loss_years(person, period):
        balance = supplied_input(person, BROUGHT_FORWARD, year)
        if balance is not None:
            total = _balance_with_history(person, year, balance, total)
            if split:
                # A balance restates outstanding losses, never adds to them.
                for_any_trade = np.minimum(for_any_trade, total)
        relief, for_any_trade = _use_losses(person, year, total, for_any_trade)
        total = person("ni_class_4_trading_loss", year) + total - relief
    return total, for_any_trade


def _balance_with_history(person, period, balance, history):
    # A default zero alongside a receipt cannot erase documented losses.
    return np.where(
        (balance == 0) & (person("carried_interest_profits", period) > 0),
        history,
        np.maximum(balance, 0),
    )


def _loss_years(person, period) -> list:
    """The years before ``period`` from the first one a loss is supplied for."""
    supplied = [
        known.start.year
        for variable in LOSS_INPUTS
        for known in supplied_input_periods(person, variable)
        if known.start < period.start
    ]
    if not supplied:
        return []
    return [
        period.offset(-years_back, "year")
        for years_back in range(period.start.year - min(supplied), 0, -1)
    ]


def class_4_losses_brought_forward(person, period):
    split = any(
        _has_carried_interest(person, year) for year in _loss_years(person, period)
    )
    return _opening_balance(person, period, split)[0]


def class_4_opening_losses(person, period):
    """Outstanding losses and the part evidenced as deducted from income."""
    total = np.maximum(person(BROUGHT_FORWARD, period), 0)
    if not _has_carried_interest(person, period):
        return total, None
    history, for_any_trade = _opening_balance(person, period, split=True)
    balance = supplied_input(person, BROUGHT_FORWARD, period)
    if balance is not None:
        total = _balance_with_history(person, period, balance, history)
    return total, np.minimum(for_any_trade, total)


def class_4_loss_relief(person, period):
    total, for_any_trade = class_4_opening_losses(person, period)
    return _use_losses(person, period, total, for_any_trade)[0]
