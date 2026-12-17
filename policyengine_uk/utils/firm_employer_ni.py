"""Firm-level secondary Class 1 contributions from aggregate payroll.

The current year's variables and the previous-year estimate in
``firm_prior_year_secondary_class_1_liabilities`` share these, so that the
estimate applies the same approximation at the previous year's parameters.
"""

import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, min_

from policyengine_uk.utils.supplied_inputs import supplied_for_firms


def secondary_threshold(parameters) -> float:
    """The annual secondary threshold, from the parameters at an instant."""
    class_1 = parameters.gov.hmrc.national_insurance.class_1
    return class_1.employer_scale.components[1].threshold * WEEKS_IN_YEAR


def minimum_wage_cost(firm, period, parameters):
    """Extra pay for the firm's low-paid blocks in ``period`` to reach their
    minimum wage rates in ``parameters``: each block's shortfall, floored at
    zero, summed over the adult, 18 to 20, under-18 and apprentice blocks."""
    minimum_wage = parameters.gov.hmrc.minimum_wage
    amounts = minimum_wage.non_apprentice.amounts
    if not len(amounts):
        # The age rates and the apprenticeship rate both start in October
        # 2010, so at 30 April of 2010 and earlier the scale is empty, the
        # apprentice parameter does not exist and the floor does not apply.
        return np.zeros(firm.count)
    # The compiled scale orders brackets by age from fixed thresholds (0, 18,
    # 21, 23, 25), so its first amount is the under-18 rate, its second the
    # 18 to 20 rate and its last the adult rate, as in
    # esa_exempt_work_higher_earnings_limit.
    blocks = (
        ("firm_low_paid", amounts[-1]),
        ("firm_low_paid_18_to_20", amounts[1]),
        ("firm_low_paid_under_18", amounts[0]),
        ("firm_low_paid_apprentice", minimum_wage.apprentice),
    )
    cost = np.zeros(firm.count)
    for prefix, rate in blocks:
        hours = max_(firm(f"{prefix}_hours", period), 0)
        paybill = max_(firm(f"{prefix}_paybill", period), 0)
        cost = cost + max_(rate * hours - paybill, 0)
    return cost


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


def secondary_class_1(firm, period, earnings_above_threshold, parameters):
    """Secondary contributions on ``earnings_above_threshold`` less the
    zero-rated earnings in ``period``, at the rate in ``parameters``."""
    class_1 = parameters.gov.hmrc.national_insurance.class_1
    rate = class_1.employer_scale.components[1].rate
    zero_rated = firm("firm_zero_rated_class_1_earnings", period)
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
