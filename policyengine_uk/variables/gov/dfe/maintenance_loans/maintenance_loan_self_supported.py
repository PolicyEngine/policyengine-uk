from policyengine_uk.model_api import *


class maintenance_loan_self_supported(Variable):
    value_type = bool
    entity = Person
    label = "Student supported themselves for three years before the course"
    documentation = (
        "Whether the student supported themselves out of their earnings for periods of at least three years in all "
        "before the first academic year of the course. Time on training for the unemployed, on benefit while "
        "available for work, on a state studentship or on a disability or sickness benefit counts too "
        "(Education (Student Support) Regulations 2011 Sch 4 para 2(1)(k)). Such a student is independent, so the "
        "parents' income doesn't count. The default is false."
    )
    default_value = False
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/schedule/4/paragraph/2"
