"""The VAT flat rate scheme (VAT Regulations 1995 Part VIIA).

Who may use it (regs 55L, 55M) and what a member owes (regs 55C(4), 55E,
55JB, 55K, 55KA). firm_tax_change_total works out the reform's rules at the
baseline's VAT rates in a branch of the reform with those rates, so these
helpers read the rates from the parameters they are given, or, in
flat_rate_liability, through firm_vat_on_capital_goods_sales.
"""

from fractions import Fraction
from math import lcm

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
    reform neutralises it. A firm excluded from the scheme, one whose income
    in the next 30 days alone was expected to pass the leaving limit (reg
    55M(1)(b)), and one with sales under the second-hand or tour operators'
    margin schemes never meet them.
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
    thirty_days = firm("firm_flat_rate_30_day_income_over_limit", period)
    margin_schemes = (firm("firm_margin_scheme_sales", period) > 0) | (
        firm("firm_tour_operators_margin_scheme_sales", period) > 0
    )
    return (
        within_limits
        & ~thirty_days
        & ~margin_schemes
        & ~firm("firm_excluded_from_flat_rate_scheme", period)
    )


def limited_cost_trader(firm, period, parameters, flat_rate_turnover):
    """Whether the firm is a limited cost trader (reg 55A(4)): from 1 April
    2017, and either computed from its spending on relevant goods, where
    that is supplied, or taken from firm_is_limited_cost_trader. The
    spending must be less than the share of turnover, exactly: see
    ``_exact_turnover``."""
    p = parameters.gov.hmrc.vat.flat_rate.limited_cost_trader
    if not p.in_effect:
        return np.zeros(firm.count, dtype=bool)
    spending = _pennies(firm("firm_flat_rate_relevant_goods_expenditure", period))
    turnover, scale = _exact_turnover(firm, period, parameters, flat_rate_turnover)
    share = _fraction(p.turnover_share)
    below_share = spending * share.denominator * scale < turnover * share.numerator
    below_minimum = spending < _pennies(p.minimum_expenditure)
    return where(
        firm("firm_flat_rate_relevant_goods_supplied", period),
        below_share | below_minimum,
        firm("firm_is_limited_cost_trader", period),
    )


# How far, in single-precision spacings, firm_flat_rate_turnover may lie
# from the turnover worked out again from its parts and still be taken as
# that turnover: the error of storing each part and adding them.
TURNOVER_SPACINGS = 8
# The largest denominator of a share or VAT rate taken as an exact fraction.
MAX_DENOMINATOR = 1_000_000


def _exact_turnover(firm, period, parameters, flat_rate_turnover):
    """The flat rate turnover in pennies times ``scale``, a whole number, and
    ``scale``. Model values are single precision, which holds turnover only
    to 1.5625p above £131,072 and makes the sum of its parts miss a whole
    number of pennies, so a share of it can fall either side of spending
    equal to it. So the turnover is worked out again in double precision
    from its parts, as firm_flat_rate_turnover and firm_output_vat define
    it: each supply to the penny, plus output VAT at the rates in
    ``parameters`` as exact fractions. That is whole in pennies times the
    rates' common denominator. A firm whose ``flat_rate_turnover`` is not
    that sum, within TURNOVER_SPACINGS, as where it is supplied or a reform
    defines it otherwise, keeps ``flat_rate_turnover`` (in pennies times
    ``scale``). It is exact where each supply is under £131,072, which
    single precision holds to the penny; above that, the stored supply may
    already have lost its pennies. A share or rate with a denominator above
    MAX_DENOMINATOR is taken at the nearest fraction that has one. The
    products are double precision, so the test is exact for rates and shares
    with small denominators, such as the statutory 2%, 20% and 5%; very large
    denominators can take them past 2**53 and lose exactness."""
    vat = parameters.gov.hmrc.vat
    standard_rate = _fraction(vat.standard_rate)
    reduced_rate = _fraction(vat.reduced_rate)
    scale = lcm(standard_rate.denominator, reduced_rate.denominator)
    standard = _pennies(firm("firm_standard_rated_supplies", period))
    reduced = _pennies(firm("firm_reduced_rated_supplies", period))
    untaxed = _pennies(firm("firm_zero_rated_supplies", period)) + _pennies(
        firm("firm_exempt_supplies", period)
    )
    rebuilt = (
        (standard + reduced + untaxed) * scale
        + standard * standard_rate.numerator * (scale // standard_rate.denominator)
        + reduced * reduced_rate.numerator * (scale // reduced_rate.denominator)
    )
    stored = np.asarray(flat_rate_turnover, dtype=np.float32)
    tolerance = TURNOVER_SPACINGS * np.spacing(np.abs(stored)).astype(float)
    agrees = np.abs(rebuilt / (100 * scale) - stored) <= tolerance
    return where(agrees, rebuilt, stored.astype(float) * 100 * scale), scale


def _pennies(amount):
    """A sum of money in whole pennies, in double precision."""
    return np.round(np.asarray(amount, dtype=float) * 100)


def _fraction(value):
    """``value``, a share or rate, as an exact fraction of whole numbers."""
    return Fraction(str(float(value))).limit_denominator(MAX_DENOMINATOR)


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
    """The percentage of VAT-inclusive turnover, plus VAT on sales of
    capital goods whose input VAT was claimed, which are not relevant
    supplies (reg 55C(4), firm_vat_on_capital_goods_sales), less input VAT
    claimed on capital goods over £2,000 (reg 55E). It can be negative, a
    repayment."""
    sales_vat = firm("firm_vat_on_capital_goods_sales", period)
    capital_goods = max_(firm("firm_flat_rate_capital_goods_input_vat", period), 0)
    return percentage * flat_rate_turnover + sales_vat - capital_goods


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
