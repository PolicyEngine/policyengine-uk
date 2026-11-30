from policyengine_uk.model_api import *


class uc_student_income_assessment_periods_in_award(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit assessment periods with student income in the award"
    documentation = (
        "Number of the course year's student-income assessment periods covered "
        "by the modelled award. Supply a lower count for a late claim or an "
        "award covering part of the course year. Otherwise the model uses all "
        "the course year's student-income assessment periods."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/71/2026-11-25"

    def formula(person, period, parameters):
        return person("uc_student_income_assessment_periods", period)
