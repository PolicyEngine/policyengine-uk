from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import (
    director_paydays,
    employee_additional_rate,
    full_year_director_schedule,
    monthly_primary_threshold,
)


class ni_class_1_employee_additional(Variable):
    label = "NI Class 1 employee-side additional contributions"
    documentation = (
        "The model assumes ordinary employees receive pay at each month end "
        "from April to the following March "
        "and applies that day's additional rate above the monthly equivalent "
        "of the upper earnings limit. For full-year category A directors in "
        "2022–23 and 2023–24 it allocates the annual contribution evenly "
        "across liable paydays."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/8"

    def formula(person, period, parameters):
        income = person("ni_class_1_income", period)
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        # SSCBA 1992 s. 6(1)(a): no contribution is payable on earnings that do
        # not exceed the primary threshold, even where a reform puts the upper
        # earnings limit below it.
        primary_threshold = monthly_primary_threshold(
            period, class_1.employee_scale.components[1].threshold
        )
        upper_earnings_limit = (
            class_1.employee_scale.components[2].threshold
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        upper_earnings_limit_income = (income > primary_threshold) * max_(
            income - upper_earnings_limit, 0
        )
        ordinary = (
            employee_additional_rate(parameters, period) * upper_earnings_limit_income
        )
        directors = full_year_director_schedule(class_1)
        if directors is None:
            return ordinary

        # Match the annual primary component; this is not an interim payroll charge.
        scale = directors.employee_scale
        # ni_class_1_employee charges only the liable paydays, so spread the
        # charge on their earnings over them.
        paydays = director_paydays(person, period.this_year)
        paydays = where(paydays > 0, paydays, MONTHS_IN_YEAR)
        annual_income = person("ni_class_1_income", period.this_year) * (
            paydays / MONTHS_IN_YEAR
        )
        annual_additional = scale.rates[2] * max_(
            annual_income - scale.thresholds[2], 0
        )
        return where(
            person("is_full_year_category_a_director", period.this_year),
            where(
                person("ni_class_1_primary_liable", period),
                annual_additional / paydays,
                0,
            ),
            ordinary,
        )
