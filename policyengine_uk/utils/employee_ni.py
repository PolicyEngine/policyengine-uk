from policyengine_core.model_api import where
from policyengine_core.periods import MONTH, YEAR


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


def average_employee_additional_rate(parameters, period):
    """Average the payday rates for annual pay spread evenly across months."""
    months = period.get_subperiods(MONTH)
    total = sum(employee_additional_rate(parameters, month) for month in months)
    return total / len(months)
