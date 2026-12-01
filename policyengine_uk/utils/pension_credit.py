"""Calculate Pension Credit amounts at the precision their rules use."""

import numpy as np

from policyengine_uk.model_api import WEEKS_IN_YEAR, max_, min_, where


def employed_earnings_sources(parameters, period) -> list:
    """Employment income and the statutory payments that the State Pension
    Credit Regulations 2002 reg. 17A(2) make earnings of an employed earner.

    The Schedule VI earnings disregard and the income tax payable on earnings
    (pension_credit_earnings_income_tax) both read this one list.
    """
    guarantee_credit = parameters(period).gov.dwp.pension_credit.guarantee_credit
    return ["employment_income"] + list(guarantee_credit.statutory_payments)


def annual_amount_at_stored_precision(amount):
    """Recover whole pennies where they match the stored amount's precision."""
    precise = amount.astype(np.float64)
    pennies = np.round(precise, 2)
    # Core stores amounts in single precision. If the penny value occupies
    # the same representable slot, use that value. Keep finer amounts that
    # the stored value can distinguish, including forecasts and reforms.
    return where(pennies.astype(amount.dtype) == amount, pennies, precise)


def round_weekly_maximum_pence(weekly_amount):
    """Express a weekly Savings Credit maximum in whole pence, halves up."""
    return np.floor(np.round(weekly_amount * 100, 8) + 0.5)


def weekly_savings_credit_amounts(benunit, period, parameters):
    """Return statutory amounts A and B in whole weekly pence."""
    pc = parameters(period).gov.dwp.pension_credit
    sc = pc.savings_credit
    relationship = benunit("relation_type", period)
    couple = relationship == relationship.possible_values.COUPLE
    threshold = where(couple, sc.threshold.COUPLE, sc.threshold.SINGLE)
    guarantee_rates = pc.guarantee_credit.minimum_guarantee
    annual_rate = where(couple, guarantee_rates.COUPLE, guarantee_rates.SINGLE)
    annual_rate = annual_rate * WEEKS_IN_YEAR

    standard = benunit("standard_minimum_guarantee", period)
    minimum = benunit("minimum_guarantee", period)
    # Read the standard rate directly when it matches the stored amount.
    # This retains the parameter's precision across projection and uprating.
    standard_annual = where(
        annual_rate.astype(standard.dtype) == standard,
        annual_rate,
        annual_amount_at_stored_precision(standard),
    )
    minimum_annual = where(
        minimum == standard, standard_annual, annual_amount_at_stored_precision(minimum)
    )
    qualifying_income = annual_amount_at_stored_precision(
        benunit("savings_credit_income", period)
    )
    assessed_income = annual_amount_at_stored_precision(
        benunit("pension_credit_income", period)
    )

    maximum = round_weekly_maximum_pence(
        sc.rate.phase_in * max_(standard_annual / WEEKS_IN_YEAR - threshold, 0)
    )
    # Regulation 7(4) resolves fractions of a penny in the claimant's favour.
    # Suppress only floating-point noise from the weekly arithmetic.
    phase_in = sc.rate.phase_in * max_(qualifying_income / WEEKS_IN_YEAR - threshold, 0)
    withdrawal = (
        sc.rate.phase_out * max_(assessed_income - minimum_annual, 0) / WEEKS_IN_YEAR
    )
    amount_a = min_(maximum, np.ceil(np.round(phase_in * 100, 8)))
    amount_b = np.floor(np.round(withdrawal * 100, 8))
    return amount_a, amount_b
