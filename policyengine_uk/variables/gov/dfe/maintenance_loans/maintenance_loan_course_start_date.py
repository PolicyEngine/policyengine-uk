from policyengine_uk.model_api import *


class maintenance_loan_course_start_date(Variable):
    value_type = int
    entity = Person
    label = "Start date of the course for maintenance loan assessment"
    documentation = (
        "Course start date as YYYYMMDD. For students who transfer, enter the "
        "start of the original course if the student finance cohort carries "
        "over. The model assumes a course starting in September of the "
        "modelled year when the start date is unknown."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/2"

    def formula(person, period, parameters):
        return period.start.year * 10_000 + 901
