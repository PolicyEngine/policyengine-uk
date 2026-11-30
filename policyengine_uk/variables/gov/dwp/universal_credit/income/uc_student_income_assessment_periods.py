from policyengine_uk.model_api import *


class uc_student_income_assessment_periods(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit assessment periods for student income in the course year"
    documentation = (
        "Number of monthly assessment periods over which Universal Credit "
        "spreads student income for the course year or shorter course. Include "
        "the start period and any equivalent periods before the claim began. "
        "Exclude the period in which the long vacation begins, periods wholly "
        "within it and the period in which the course ends. The annual model "
        "assumes 12 assessment periods when course timing is unavailable."
    )
    definition_period = YEAR
    default_value = MONTHS_IN_YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68/2026-11-25",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/71/2026-11-25",
    )
