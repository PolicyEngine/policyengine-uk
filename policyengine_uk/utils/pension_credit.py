import numpy as np


def annual_cash(amount):
    """Recover annual cash pennies from the model's stored source amounts."""
    precise = amount.astype(np.float64)
    cash = np.round(precise, 2)
    return np.where(cash.astype(amount.dtype) == amount, cash, precise)


def round_pence(pence, *, up):
    """Round cash pence after removing float64 arithmetic noise."""
    precise = np.round(pence, 10)
    return np.ceil(precise) if up else np.floor(precise)


def employed_earnings_sources(parameters, period) -> list:
    """Employment income and the statutory payments that the State Pension
    Credit Regulations 2002 reg. 17A(2) make earnings of an employed earner.

    The Schedule VI earnings disregard and the income tax payable on earnings
    (pension_credit_earnings_income_tax) both read this one list.
    """
    guarantee_credit = parameters(period).gov.dwp.pension_credit.guarantee_credit
    return ["employment_income"] + list(guarantee_credit.statutory_payments)
