import numpy as np
from policyengine_core.model_api import WEEKS_IN_YEAR, max_, where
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


def full_year_director_schedule(class_1):
    """The annual employee schedule for full-year category A directors.

    None in years without one. Only 2022-23 and 2023-24 have one, because the
    Class 1 rates changed during those years and the law gives directors one
    rate for the whole year. `class_1` is a Class 1 parameter node.
    """
    directors = class_1.directors
    for schedule in (
        directors.full_year_category_a_2022_23,
        directors.full_year_category_a_2023_24,
    ):
        if schedule.in_effect:
            return schedule
    return None


def by_employee_schedule(person, period, parameters, amount):
    """``amount(schedule)`` for each person: with None for the ordinary employee
    schedule, and with the annual schedule for a full-year category A director.

    The whole amount is worked out for each group and only then selected. A
    reform's rate can be a 64-bit number, which changes the precision of all the
    arithmetic after it. So the ordinary rate can't move a director's amount,
    even in its last bit.
    """
    ordinary = amount(None)
    directors = full_year_director_schedule(
        parameters(period).gov.hmrc.national_insurance.class_1
    )
    if directors is None:
        return ordinary
    return where(
        person("is_full_year_category_a_director", period), amount(directors), ordinary
    )


def director_paydays(person, year):
    """How many of the year's 12 paydays a director's annual charge covers.

    No contribution is due on earnings paid before 16 or after pensionable age
    (SSCBA 1992 s. 6(1) and (3)). A director's thresholds are still those of the
    whole year, so the annual schedule applies to the earnings paid on these
    paydays, not to a share of the charge on the year's earnings.
    """
    return sum(
        person("ni_class_1_primary_liable", month).astype(np.float32)
        for month in year.get_subperiods(MONTH)
    )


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
