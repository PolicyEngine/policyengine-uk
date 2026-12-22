"""The main-rate first-year allowance (section 45U of the Capital Allowances
Act 2001) and the order in which the annual investment allowance is used.

The allowance started on 1 January 2026 at 40% and is announced to rise to 50%
on 1 January 2027, while the model's years run from April to March. So each
year's qualifying spend is in two parts, by when it was incurred: to 31
December, at the rate on 30 April, and from 1 January, at the rate that day.
``firm_main_rate_first_year_allowance_share_from_1_january`` gives the second
part's share of the spend.
"""

import numpy as np
from policyengine_core.model_api import max_, where

from policyengine_uk.utils.annual_investment_allowance import (
    allowance_on_spend,
    transition_restriction,
)


def main_rate_first_year_allowance_rates(parameters, period) -> tuple:
    """The allowance's rates for spend incurred in the year to 31 December and
    from 1 January. ``main_rate`` keeps its calendar dates
    (``preserve_calendar_dates``)."""
    year = period.start.year
    return tuple(
        parameters(
            instant
        ).gov.hmrc.corporation_tax.capital_allowances.first_year_allowances.main_rate
        for instant in (f"{year}-04-30", f"{year + 1}-01-01")
    )


def main_rate_first_year_allowance_spend(firm, period) -> tuple:
    """New main-rate spend that full expensing does not cover: incurred in the
    year to 31 December, and from 1 January."""
    spend = firm("firm_main_pool_new_expenditure_after_full_expensing", period)
    share = np.clip(
        firm("firm_main_rate_first_year_allowance_share_from_1_january", period),
        0,
        1,
    )
    from_january = spend * share
    return spend - from_january, from_january


def main_rate_spend_after_aia(firm, period) -> tuple:
    """The same two parts, less the annual investment allowance on each."""
    to_december, from_january = main_rate_first_year_allowance_spend(firm, period)
    aia_from_january = firm("firm_aia_main_pool_new_from_1_january", period)
    aia_to_december = firm("firm_aia_main_pool_new", period) - aia_from_january
    return to_december - aia_to_december, from_january - aia_from_january


def annual_investment_allowance_on_new_plant(firm, period, parameters) -> dict:
    """The annual investment allowance on new plant, by part of the spend.

    The allowance goes first to second-hand special-rate spend, then to new
    special-rate spend with no first-year allowance, then to second-hand
    main-rate spend. What is left goes to new special-rate spend with the
    special-rate first-year allowance and to the two parts of new main-rate
    spend that full expensing does not cover, lowest first-year allowance rate
    first. On a tie the order is special-rate, to December, from January.
    """
    restriction = transition_restriction(firm, period, parameters)
    special_rate = parameters(
        period
    ).gov.hmrc.corporation_tax.capital_allowances.first_year_allowances.special_rate
    rate_to_december, rate_from_january = main_rate_first_year_allowance_rates(
        parameters, period
    )
    to_december, from_january = main_rate_first_year_allowance_spend(firm, period)
    special_available = firm("firm_special_rate_first_year_allowance_available", period)
    special_spend = firm(
        "firm_special_rate_new_expenditure_outside_special_tax_site", period
    )

    remaining = max_(
        firm("firm_annual_investment_allowance_limit", period)
        - firm("firm_aia_special_rate_used", period),
        0,
    )
    spend_ahead = firm("firm_capex_special_rate_used", period)
    special_first = where(special_available, 0, special_spend)
    special_without_allowance = allowance_on_spend(
        special_first, spend_ahead, remaining, restriction
    )
    spend_ahead = (
        spend_ahead + special_first + firm("firm_capex_main_pool_used", period)
    )
    remaining = max_(
        remaining - special_without_allowance - firm("firm_aia_main_pool_used", period),
        0,
    )
    parts = [
        ("special_rate", special_rate, where(special_available, special_spend, 0)),
        ("to_december", rate_to_december, to_december),
        ("from_january", rate_from_january, from_january),
    ]
    allowance = {}
    # Sorting is stable, so a tie keeps the order above.
    for name, _, spend in sorted(parts, key=lambda part: part[1]):
        allowance[name] = allowance_on_spend(spend, spend_ahead, remaining, restriction)
        remaining = remaining - allowance[name]
        spend_ahead = spend_ahead + spend
    allowance["special_rate"] = allowance["special_rate"] + special_without_allowance
    return allowance
