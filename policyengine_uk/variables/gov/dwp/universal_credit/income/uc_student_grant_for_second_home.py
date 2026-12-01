from policyengine_uk.model_api import *


class uc_student_grant_for_second_home(Variable):
    value_type = float
    entity = Person
    label = "Student grant for maintaining a second home"
    documentation = (
        "Part of a student grant earmarked for maintaining a home other "
        "than the one the student occupies during the course. Enter the "
        "amount that covers rent for which the award includes a Universal "
        "Credit housing costs element."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/70"
