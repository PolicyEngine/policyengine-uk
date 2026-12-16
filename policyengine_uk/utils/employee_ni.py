import numpy as np
from policyengine_core.periods import MONTH, YEAR

from policyengine_uk.utils.capital_valuation import exact_amount


def class_1_pence(amount):
    """Round Class 1 in pounds to pence, dropping an exact halfpenny (reg. 12)."""
    pence = np.round(np.asarray(amount, dtype=np.float64) * 100, 6)
    return np.ceil(pence - 0.5)


def director_class_1(earnings, scale):
    """Annual main and additional contributions in pounds (HMRC CA44, para 40).

    Round each band separately before adding them or allocating them to months.
    """
    income = exact_amount(earnings)
    primary, upper = scale.thresholds[1:3]
    main_band = np.clip(income - primary, 0, upper - primary)
    upper_band = np.maximum(income - upper, 0)
    return (
        class_1_pence(main_band * scale.rates[1]) / 100,
        class_1_pence(upper_band * scale.rates[2]) / 100,
    )


def employee_additional_rate(parameters, month):
    """Ordinary Class 1 additional rate on the model month's payday.

    The model year labels the tax year starting in April. Only the additional
    rate retains calendar dates, so January to March paydays fall in the next
    calendar year. Move the month before taking its end for leap years.
    """
    if month.start.month < 4:
        month = month.offset(1, YEAR)
    class_1 = parameters(month.stop).gov.hmrc.national_insurance.class_1
    return class_1.employee_scale.components[2].rate


def average_employee_additional_rate(parameters, period):
    """Average the payday rates for annual pay spread evenly across months."""
    months = period.get_subperiods(MONTH)
    total = sum(employee_additional_rate(parameters, month) for month in months)
    return total / len(months)
