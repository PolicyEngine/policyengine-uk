from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import director_class_1, employee_additional_rate


class ni_class_1_employee_additional(Variable):
    label = "NI Class 1 employee-side additional contributions"
    documentation = (
        "The model assumes ordinary employees receive pay at each month end "
        "from April to the following March "
        "and applies that day's additional rate above the monthly equivalent "
        "of the upper earnings limit. For full-year category A directors in "
        "2022–23 it rounds the annual additional contribution separately to "
        "the nearest penny, dropping an exact halfpenny, and divides it equally "
        "between twelve months."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/4/section/8",
        "https://www.legislation.gov.uk/uksi/2001/1004/regulation/8",
        "https://www.legislation.gov.uk/uksi/2001/1004/regulation/12",
        "https://www.gov.uk/government/publications/ca44-national-insurance-for-company-directors",
    )

    def formula(person, period, parameters):
        income = person("ni_class_1_income", period)
        class_1 = parameters(period).gov.hmrc.national_insurance.class_1
        upper_earnings_limit = (
            class_1.employee_scale.components[2].threshold
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        upper_earnings_limit_income = max_(income - upper_earnings_limit, 0)
        ordinary = (
            employee_additional_rate(parameters, period) * upper_earnings_limit_income
        )
        directors = class_1.directors.full_year_category_a_2022_23
        if not directors.in_effect:
            return ordinary

        _, annual_additional = director_class_1(
            person("ni_class_1_income", period.this_year), directors.employee_scale
        )
        return where(
            person("is_full_year_category_a_director", period.this_year),
            annual_additional / MONTHS_IN_YEAR,
            ordinary,
        )
