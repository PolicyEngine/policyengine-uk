from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dfe.maintenance_loans.maintenance_loan import (
    maintenance_loan_excluding_special_support,
)


class available_student_maintenance_loan(Variable):
    value_type = float
    entity = Person
    label = "Available maintenance component of the student loan"
    documentation = (
        "Maintenance loan available before the student finance means test. "
        "A verified maximum applies in any finance system. Otherwise the "
        "model uses the 2016/17 to 2026/27 full-year, full-time English "
        "schedule for the 2016 cohort. Use a verified maximum for other "
        "schedules, including final years and courses with additional weeks."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "student_on_current_course"
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/69"

    def formula(person, period, parameters):
        verified = person("student_maintenance_loan_maximum", period)
        p = parameters(period).gov.dfe.maintenance_loans.full_time
        standard_schedule = (
            p.maximum_in_effect
            & person("maintenance_loan_in_england_system", period)
            & person("is_in_full_time_education", period)
            & (
                person("maintenance_loan_course_start_date", period)
                >= p.cohort_start_date
            )
        )
        estimate = maintenance_loan_excluding_special_support(
            person, period, parameters, person("maintenance_loan_maximum", period)
        )
        return where(verified >= 0, verified, where(standard_schedule, estimate, 0))
