from policyengine_core.periods import YEAR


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
