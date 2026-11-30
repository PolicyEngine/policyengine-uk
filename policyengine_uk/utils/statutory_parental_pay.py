import numpy as np


def meets_statutory_pay_qualifying_conditions(
    parameters, period, qualifying_year, weekly_earnings, employment_weeks
):
    """Check the qualifying-year National Insurance limit and continuous work."""
    payment_year = period.start.year
    year = np.where(qualifying_year == 0, payment_year, qualifying_year)
    supported = (year >= 2015) & (year <= payment_year)
    candidates = supported & (employment_weeks >= 26) & (weekly_earnings >= 0)
    eligible = np.zeros_like(candidates)
    for tax_year in np.unique(year[candidates]):
        national_insurance = parameters(f"{tax_year}-04-06").gov.hmrc.national_insurance
        limit = national_insurance.class_1.thresholds.lower_earnings_limit
        eligible |= candidates & (year == tax_year) & (weekly_earnings >= limit)
    return eligible


def statutory_maternity_pay_for_weeks(weekly_rate, weeks, maximum_weeks):
    """Round each full or partial week up to the next penny."""
    payable = np.clip(weeks, 0, maximum_weeks).astype(float)
    whole_weeks = np.floor(payable)
    weekly_pence = weekly_rate * 100
    # Discard float32 input noise before rounding to whole pence.
    full_pence = np.ceil(np.round(weekly_pence, 3))
    partial_pence = np.ceil(np.round((payable - whole_weeks) * weekly_pence, 3))
    return (whole_weeks * full_pence + partial_pence) / 100
