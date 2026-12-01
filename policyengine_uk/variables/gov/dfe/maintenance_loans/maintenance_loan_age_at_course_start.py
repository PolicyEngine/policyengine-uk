from policyengine_uk.model_api import *


class maintenance_loan_age_at_course_start(Variable):
    value_type = int
    entity = Person
    label = "Age at the start of the first academic year"
    documentation = (
        "Age on the first day of the first academic year. Enter the age "
        "on that date when the student has since turned 60. The model "
        "estimates it from current age and the first academic year."
    )
    definition_period = YEAR

    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/68"

    def formula(person, period, parameters):
        start_year = person("maintenance_loan_course_start_date", period) // 10_000
        years_since_start = max_(0, period.start.year - start_year)
        return max_(0, person("age", period) - years_since_start)
