from policyengine_uk.model_api import *


class student_on_current_course(Variable):
    value_type = bool
    entity = Person
    label = "On a current course of education, study or training"
    documentation = (
        "Whether the person undertakes the course during the modelled year. "
        "The model uses full-time course status, current higher education "
        "status or corroborated tertiary enrolment. Set directly for other "
        "courses of study or if the student has already left the course."
    )
    definition_period = YEAR

    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/68"

    def formula(person, period, parameters):
        education = person("current_education", period)
        return (
            person("is_in_full_time_education", period)
            | person("in_HE", period)
            | (
                (education == education.possible_values.TERTIARY)
                & person("maintenance_loan_in_higher_education", period)
            )
        )
