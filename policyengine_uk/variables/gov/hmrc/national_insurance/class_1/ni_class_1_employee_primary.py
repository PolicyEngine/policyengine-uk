from policyengine_uk.model_api import *
from policyengine_uk.utils.employee_ni import (
    director_paydays,
    full_year_director_schedule,
)


class ni_class_1_employee_primary(Variable):
    label = "NI Class 1 employee-side primary contributions"
    documentation = (
        "Enter the main contribution paid after any contracted-out rebate, "
        "excluding additional NI. The calculated amount is before the rebate. "
        "An entry for any month leaves the Class 4 calculation based on "
        "the supplied payment for that month, which can leave Class 4 too "
        "high after a rebate. For two jobs in 2015–16, "
        "also enter the combined qualifying earnings "
        "in ni_class_1_contracted_out_earnings, even if no contribution was paid."
    )
    entity = Person
    definition_period = MONTH
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/8"

    def formula(person, period, parameters):
        income = person("ni_class_1_income", period)
        parameters = parameters(period).gov.hmrc.national_insurance.class_1

        # Thresholds are weekly, so multiply by weeks in year and divide by months in year
        primary_threshold = (
            parameters.employee_scale.components[1].threshold
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )
        upper_earnings_limit = (
            parameters.employee_scale.components[2].threshold
            * WEEKS_IN_YEAR
            / MONTHS_IN_YEAR
        )

        upper_earnings_limit_income = max_(income - upper_earnings_limit, 0)
        # A reform can put the limit below the threshold. No earnings then lie
        # above the threshold and within the limit.
        primary_threshold_income = max_(
            max_(income - primary_threshold, 0) - upper_earnings_limit_income, 0
        )

        ordinary = (
            parameters.employee_scale.components[1].rate * primary_threshold_income
        )
        directors = full_year_director_schedule(parameters)
        if directors is None:
            return ordinary

        # These are annual earnings-period amounts, allocated to liable paydays.
        scale = directors.employee_scale
        # ni_class_1_employee charges only the liable paydays, so spread the
        # charge on their earnings over them.
        paydays = director_paydays(person, period.this_year)
        paydays = where(paydays > 0, paydays, MONTHS_IN_YEAR)
        annual_income = person("ni_class_1_income", period.this_year) * (
            paydays / MONTHS_IN_YEAR
        )
        annual_primary = scale.rates[1] * min_(
            max_(annual_income - scale.thresholds[1], 0),
            scale.thresholds[2] - scale.thresholds[1],
        )
        return where(
            person("is_full_year_category_a_director", period.this_year),
            where(
                person("ni_class_1_primary_liable", period), annual_primary / paydays, 0
            ),
            ordinary,
        )
