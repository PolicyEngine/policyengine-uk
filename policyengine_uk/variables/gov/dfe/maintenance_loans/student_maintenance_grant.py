from policyengine_uk.model_api import *


class student_maintenance_grant(Variable):
    value_type = float
    entity = Person
    label = "Student grant for general course maintenance"
    documentation = (
        "Amount of the educational grant or bursary paid for the "
        "student's maintenance during the course. Enter the part that "
        "remains after removing payments for separately reported rent "
        "and named grants, and amounts earmarked for excluded purposes. "
        "The model keeps unclassified education grants separate."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2013/376/regulation/70"
