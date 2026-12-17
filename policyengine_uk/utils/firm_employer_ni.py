"""Firm-level secondary Class 1 contributions from aggregate payroll.

The current year's variables and the previous-year estimates in
``firm_prior_year_secondary_class_1_liabilities`` and
``firm_prior_year_class_1_contributions`` share these, so that the estimates
apply the same approximation at the previous year's parameters.
"""

from policyengine_core.model_api import WEEKS_IN_YEAR, max_, min_, where

from policyengine_uk.utils.supplied_inputs import supplied_for_firms


def secondary_threshold(parameters) -> float:
    """The annual secondary threshold, from the parameters at an instant."""
    class_1 = parameters.gov.hmrc.national_insurance.class_1
    return class_1.employer_scale.components[1].threshold * WEEKS_IN_YEAR


def primary_threshold(parameters) -> float:
    """The annual primary threshold, from the parameters at an instant."""
    class_1 = parameters.gov.hmrc.national_insurance.class_1
    return class_1.employee_scale.components[1].threshold * WEEKS_IN_YEAR


def primary_main_rate(parameters) -> float:
    """The main primary Class 1 rate, from the parameters at an instant."""
    class_1 = parameters.gov.hmrc.national_insurance.class_1
    return class_1.employee_scale.components[1].rate


def minimum_wage_cost(firm, period, parameters):
    """Extra pay for the firm's low-paid block in ``period`` to reach the
    adult minimum wage in ``parameters``."""
    # The compiled scale orders brackets by age, so its last amount is the
    # adult rate, as in esa_exempt_work_higher_earnings_limit. The rates start
    # in October 2010, so at 30 April of 2010 and earlier the scale is empty
    # and the floor does not apply.
    amounts = parameters.gov.hmrc.minimum_wage.non_apprentice.amounts
    adult_rate = amounts[-1] if len(amounts) else 0
    hours = max_(firm("firm_low_paid_hours", period), 0)
    paybill = max_(firm("firm_low_paid_paybill", period), 0)
    return max_(adult_rate * hours - paybill, 0)


def earnings_above_secondary_threshold(firm, period, paybill, threshold):
    """The approximation in firm_class_1_earnings_above_secondary_threshold,
    from the firm's headcounts in ``period``."""
    # Headcounts are int32; cast before multiplying by the threshold so large
    # employers do not overflow.
    employees = firm("firm_employees", period).astype(float)
    employees_below = min_(
        max_(
            firm("firm_employees_below_secondary_threshold", period).astype(float),
            0,
        ),
        employees,
    )
    paybill_below = min_(
        max_(firm("firm_paybill_below_secondary_threshold", period), 0),
        min_(paybill, employees_below * threshold),
    )
    return max_(
        (paybill - paybill_below) - (employees - employees_below) * threshold, 0
    )


def secondary_class_1(firm, period, earnings_above_threshold, parameters, year=None):
    """Secondary contributions on ``earnings_above_threshold`` less the
    zero-rated earnings in ``period`` (the input and the special tax site
    earnings), at the rate in ``parameters``. ``year`` is the year whose
    rules ``parameters`` holds, if not ``period``'s, as in the previous-year
    estimate; the site relief then follows that year's gate and thresholds."""
    from policyengine_uk.utils.special_tax_sites import (
        special_tax_site_zero_rated_earnings,
    )

    class_1 = parameters.gov.hmrc.national_insurance.class_1
    rate = class_1.employer_scale.components[1].rate
    if year is None:
        site = firm("firm_special_tax_site_zero_rated_earnings", period)
    else:
        site = special_tax_site_zero_rated_earnings(firm, period, parameters, year)
    zero_rated = firm("firm_zero_rated_class_1_earnings", period) + site
    return rate * max_(earnings_above_threshold - zero_rated, 0)


def contributions_supplied(firm, period):
    """Which firms' secondary contributions for exactly ``period`` rest on
    supplied data: the contributions themselves, earnings above the secondary
    threshold, or both paybill and headcount."""
    contributions = supplied_for_firms(
        firm, "firm_employer_ni_before_allowance", period
    )
    above_threshold = supplied_for_firms(
        firm, "firm_class_1_earnings_above_secondary_threshold", period
    )
    paybill = supplied_for_firms(firm, "firm_paybill", period)
    employees = supplied_for_firms(firm, "firm_employees", period)
    return contributions | above_threshold | (paybill & employees)


def prior_year_liabilities_supplied(firm, period):
    """Which firms' previous-year liabilities rest on supplied data for that
    year: the liabilities themselves, or its contributions or payroll."""
    return supplied_for_firms(
        firm, "firm_prior_year_secondary_class_1_liabilities", period
    ) | contributions_supplied(firm, period.last_year)


def prior_year_secondary_class_1(firm, period, parameters):
    """The firm's secondary Class 1 contributions for the year before
    ``period``, before the Employment Allowance: as supplied for that year
    (the contributions, or the year's payroll), else estimated from this
    year's payroll at that year's rules. ``parameters`` is the formula's
    parameters function; the caller must check that the previous year's
    parameters exist."""
    last_year = period.last_year
    rules = parameters(last_year)
    # This year's payroll, under last year's rules.
    above_threshold = "firm_class_1_earnings_above_secondary_threshold"
    earnings_supplied = supplied_for_firms(firm, above_threshold, period)
    estimated_earnings = where(
        earnings_supplied,
        firm(above_threshold, period),
        earnings_above_secondary_threshold(
            firm,
            period,
            paybill=firm("firm_paybill", period)
            + minimum_wage_cost(firm, period, rules),
            threshold=secondary_threshold(rules),
        ),
    )
    contributions = "firm_employer_ni_before_allowance"
    estimate = where(
        supplied_for_firms(firm, contributions, period) & ~earnings_supplied,
        firm(contributions, period),
        secondary_class_1(
            firm, period, estimated_earnings, rules, last_year.start.year
        ),
    )
    supplied = contributions_supplied(firm, last_year)
    if not supplied.any():
        return estimate
    return where(supplied, firm(contributions, last_year), estimate)
