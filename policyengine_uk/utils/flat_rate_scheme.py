"""The VAT flat rate scheme (VAT Regulations 1995 Part VIIA).

Who may use it (regs 55L, 55M) and what a member owes (regs 55E, 55JB, 55K,
55KA). Everything that depends on turnover takes ``flat_rate_turnover`` as an
argument, because it moves with the VAT rates: firm_tax_change_total works
out the reform's rules at the baseline's rates by passing the baseline's
turnover. There, a variable the reform defines other than the baseline,
including one it neutralises, is read from the reform as it stands, at the
reform's rates, in place of the baseline's formula (``_reform_value_or``).
"""

from fractions import Fraction

import numpy as np
from policyengine_core.model_api import clip, max_, where
from policyengine_core.periods import period as period_

from policyengine_uk.utils.supplied_inputs import (
    calculation_definition,
    supplied_for_firms,
)

# PolicyEngine's default category for each SIC 2007 section, used where the
# firm's category (firm_flat_rate_category) is not supplied. HMRC publishes
# no such mapping: each section is given the category most of its firms are
# likely to fall in, which is coarse (section M holds accountants at 14.5% and
# vets at 11%). Section F takes general building; labour-only building
# (14.5%) is the alternative where materials are under 10% of turnover.
# UNKNOWN has no entry and takes default_sector_rate.
SIC_SECTION_DEFAULT_CATEGORY = {
    "A": "FARMING_OR_AGRICULTURE_NOT_LISTED",
    "B": "MINING_OR_QUARRYING",
    "C": "MANUFACTURING_NOT_LISTED",
    "D": "ANY_OTHER_ACTIVITY",
    "E": "ANY_OTHER_ACTIVITY",
    "F": "GENERAL_BUILDING_OR_CONSTRUCTION",
    "G": "RETAILING_NOT_LISTED",
    "H": "TRANSPORT_OR_STORAGE",
    "I": "CATERING",
    "J": "COMPUTER_AND_IT_CONSULTANCY",
    "K": "FINANCIAL_SERVICES",
    "L": "REAL_ESTATE_NOT_LISTED",
    "M": "MANAGEMENT_CONSULTANCY",
    "N": "BUSINESS_SERVICES_NOT_LISTED",
    "O": "ANY_OTHER_ACTIVITY",
    "P": "ANY_OTHER_ACTIVITY",
    "Q": "ANY_OTHER_ACTIVITY",
    "R": "ENTERTAINMENT_OR_JOURNALISM",
    "S": "HAIRDRESSING_OR_BEAUTY",
    "T": "ANY_OTHER_ACTIVITY",
    "U": "ANY_OTHER_ACTIVITY",
}


def meets_flat_rate_scheme_limits(firm, period, parameters, flat_rate_turnover):
    """The joining limit on taxable turnover for a firm joining in the year,
    and the leaving limit on VAT-inclusive turnover for a continuing member,
    who stays in above it if next year's income is expected to be at most the
    reg 55M(2) amount. The exception applies only where the expected income
    is supplied or a reform gives it another formula, and never where a
    reform neutralises it. A firm excluded from the scheme never meets them.
    """
    p = parameters.gov.hmrc.vat.flat_rate
    name = "firm_flat_rate_expected_income_next_year"
    known = supplied_for_firms(firm, name, period) | _redefined(firm, name, period)
    if firm.simulation.tax_benefit_system.get_variable(name).is_neutralized:
        known = np.zeros(firm.count, dtype=bool)
    stays = (flat_rate_turnover <= p.leave_threshold) | (
        known & (firm(name, period) <= p.leave_exception_threshold)
    )
    within_limits = where(
        firm("firm_flat_rate_scheme_continuing_member", period),
        stays,
        firm("firm_vat_taxable_turnover", period) <= p.join_threshold,
    )
    return within_limits & ~firm("firm_excluded_from_flat_rate_scheme", period)


def flat_rate_scheme_eligible_at(firm, period, flat_rate_turnover):
    """firm_flat_rate_scheme_eligible with another ``flat_rate_turnover``.
    A supplied value stands, as does a reform's own (``_reform_value_or``)."""
    period = period_(period)
    return _reform_value_or(
        firm,
        "firm_flat_rate_scheme_eligible",
        period,
        meets_flat_rate_scheme_limits(
            firm, period, _parameters_at(firm, period), flat_rate_turnover
        ),
    )


def limited_cost_trader(firm, period, parameters, flat_rate_turnover):
    """Whether the firm is a limited cost trader (reg 55A(4)): from 1 April
    2017, and either computed from its spending on relevant goods, where
    that is supplied, or taken from firm_is_limited_cost_trader."""
    p = parameters.gov.hmrc.vat.flat_rate.limited_cost_trader
    if not p.in_effect:
        return np.zeros(firm.count, dtype=bool)
    # NOTE: spending, an amount of money, is taken to the nearest penny,
    # which undoes single-precision storage below £131,072. Turnover, which
    # can hold part of a penny of VAT, is not rounded, and the 2% share is an
    # exact fraction. So the strict test is exact on the stored turnover:
    # £2,400 is not less than 2% of £120,000 but is less than 2% of
    # £120,000.10.
    spending = _pennies(firm("firm_flat_rate_relevant_goods_expenditure", period))
    turnover = np.asarray(flat_rate_turnover, dtype=float) * 100
    share = Fraction(str(float(p.turnover_share)))
    below_share = spending * share.denominator < turnover * share.numerator
    below_minimum = spending < _pennies(p.minimum_expenditure)
    return where(
        firm("firm_flat_rate_relevant_goods_supplied", period),
        below_share | below_minimum,
        firm("firm_is_limited_cost_trader", period),
    )


def _pennies(amount):
    """A sum of money in whole pennies, in double precision."""
    return np.round(np.asarray(amount, dtype=float) * 100)


def flat_rate_percentage(firm, period, parameters, is_limited_cost_trader):
    """The flat rate percentage: the sector percentage, or the limited cost
    trader rate (reg 55KA), with the first-year discount (reg 55JB) weighted
    by the share of the year it covers, and never below 0."""
    p = parameters.gov.hmrc.vat.flat_rate
    first_year = clip(firm("firm_flat_rate_first_year_share", period), 0, 1)
    sector = (
        firm("firm_flat_rate_sector_percentage", period)
        - p.first_year_discount * first_year
    )
    lct = p.limited_cost_trader
    if lct.in_effect:
        limited_cost = (
            p.limited_cost_trader_rate * (1 - first_year)
            + lct.first_year_rate * first_year
        )
        rate = where(is_limited_cost_trader, limited_cost, sector)
    else:
        rate = sector
    return max_(rate, 0)


def flat_rate_liability(firm, period, percentage, flat_rate_turnover):
    """The percentage of VAT-inclusive turnover, less input VAT claimed on
    capital goods over £2,000 (reg 55E). It can be negative, a repayment."""
    capital_goods = max_(firm("firm_flat_rate_capital_goods_input_vat", period), 0)
    return percentage * flat_rate_turnover - capital_goods


def flat_rate_liability_at(firm, period, flat_rate_turnover):
    """firm_vat_flat_rate_liability with another ``flat_rate_turnover``: the
    limited cost trader test, the percentage and the liability all worked out
    on it. A supplied value of firm_flat_rate_limited_cost_trader,
    firm_flat_rate_percentage or firm_vat_flat_rate_liability stands, as does
    the reform's own value of one it redefines or neutralises
    (``_reform_value_or``)."""
    period = period_(period)
    parameters = _parameters_at(firm, period)
    is_limited_cost_trader = _reform_value_or(
        firm,
        "firm_flat_rate_limited_cost_trader",
        period,
        limited_cost_trader(firm, period, parameters, flat_rate_turnover),
    )
    percentage = _reform_value_or(
        firm,
        "firm_flat_rate_percentage",
        period,
        flat_rate_percentage(firm, period, parameters, is_limited_cost_trader),
    )
    return _reform_value_or(
        firm,
        "firm_vat_flat_rate_liability",
        period,
        flat_rate_liability(firm, period, percentage, flat_rate_turnover),
    )


def _parameters_at(firm, period):
    return firm.simulation.tax_benefit_system.get_parameters_at_instant(period.start)


def _reform_value_or(firm, variable_name, period, computed):
    """``computed``, which is what the baseline's formula for
    ``variable_name`` gives, with the simulation's value of the variable
    where that formula does not set it: for every firm if the simulation
    defines the variable other than its baseline (``_redefined``), and
    otherwise for the firms that supplied it."""
    if _redefined(firm, variable_name, period):
        return firm(variable_name, period)
    supplied = supplied_for_firms(firm, variable_name, period)
    if not supplied.any():
        return computed
    return where(supplied, firm(variable_name, period), computed)


def _redefined(firm, variable_name, period):
    """Whether the simulation defines ``variable_name`` for ``period``
    other than its baseline does: a reform gives it another formula, or none,
    or neutralises it (``calculation_definition``). False without a
    baseline."""
    simulation = firm.simulation
    baseline = getattr(simulation, "baseline", None)
    if baseline is None or baseline is simulation:
        return False
    period = period_(period)
    return calculation_definition(
        simulation.tax_benefit_system.get_variable(variable_name), period
    ) != calculation_definition(
        baseline.tax_benefit_system.get_variable(variable_name), period
    )
