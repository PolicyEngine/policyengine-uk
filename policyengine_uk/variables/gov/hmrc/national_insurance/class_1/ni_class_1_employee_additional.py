from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import employee_additional_rate


class ni_class_1_employee_additional(Variable):
    label = "NI Class 1 employee-side additional contributions"
    documentation = (
        "The model assumes ordinary employees receive pay at each month end "
        "from April to the following March "
        "and applies that day's additional rate above the monthly equivalent "
        "of the upper earnings limit. For full-year category A directors in "
        "2022–23 it allocates the annual contribution evenly across months."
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
        primary_threshold = (
            class_1.employee_scale.components[1].threshold
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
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
        directors = class_1.directors.full_year_category_a_2022_23
        if not directors.in_effect:
            return ordinary

        # Match the annual primary component; this is not an interim payroll charge.
        brackets = directors.employee_scale.components
        annual_income = person("ni_class_1_income", period.this_year)
        annual_additional = brackets[2].rate * (
            (annual_income > brackets[1].threshold)
            * max_(annual_income - brackets[2].threshold, 0)
        )
        return where(
            person("is_full_year_category_a_director", period.this_year),
            annual_additional / MONTHS_IN_YEAR,
            ordinary,
        )
