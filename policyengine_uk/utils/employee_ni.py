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


def primary_class_1_liable_share(person, period):
    """Share of the year's paydays on which primary Class 1 is payable."""
    months = period.get_subperiods(MONTH)
    paydays = sum(
        person("ni_class_1_primary_liable", month).astype(int) for month in months
    )
    return paydays / len(months)
