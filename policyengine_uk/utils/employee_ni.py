import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_
from policyengine_core.periods import MONTH, YEAR


def model_payday(month):
    """The last day of the month a model month stands for.

    The model year labels the tax year starting in April, so January to March
    paydays fall in the next calendar year. Move the month before taking its
    end for leap years.
    """
    if month.start.month < 4:
        month = month.offset(1, YEAR)
    return month.stop


def employee_additional_rate(parameters, month):
    """Ordinary Class 1 additional rate on the model month's payday.

    Only the additional rate retains calendar dates.
    """
    class_1 = parameters(model_payday(month)).gov.hmrc.national_insurance.class_1
    return class_1.employee_scale.components[2].rate


def average_employee_additional_rate(parameters, period):
    """Average the payday rates for annual pay spread evenly across months."""
    months = period.get_subperiods(MONTH)
    total = sum(employee_additional_rate(parameters, month) for month in months)
    return total / len(months)


def primary_class_1_on_pay(person, period, parameters, pay):
    """Primary Class 1 on annual pay spread evenly over the year's paydays,
    on those when the person's age makes it payable.

    The main rate and thresholds are the year's, and the additional rate is
    the one in force on each payday.
    """
    scale = parameters(period).gov.hmrc.national_insurance.class_1.employee_scale
    primary_threshold = scale.components[1].threshold * WEEKS_IN_YEAR
    upper_earnings_limit = scale.components[2].threshold * WEEKS_IN_YEAR
    above_limit = max_(0, pay - upper_earnings_limit)
    main_band = max_(0, pay - primary_threshold) - above_limit
    months = period.get_subperiods(MONTH)
    liable = [person("ni_class_1_primary_liable", month) for month in months]
    # Weight the rates rather than add monthly amounts, in the pay's float32,
    # so that a full year is charged exactly as on annual pay.
    share = sum(liable_month.astype(int) for liable_month in liable) / len(months)
    additional_rate = sum(
        liable_month * employee_additional_rate(parameters, month)
        for liable_month, month in zip(liable, months)
    ) / len(months)
    return (
        share.astype(np.float32) * (scale.components[1].rate * main_band)
        + additional_rate.astype(np.float32) * above_limit
    )
