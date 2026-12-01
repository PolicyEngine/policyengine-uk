from policyengine_uk.model_api import *


class maintenance_loan_age_at_relevant_date(Variable):
    value_type = int
    entity = Person
    label = "Maintenance loan age on the relevant date"
    documentation = (
        "Student's age on the first day of the first academic year of the "
        "course. Uses the simulation year's age as a proxy when this age "
        "is not supplied."
    )
    definition_period = YEAR
    unit = "year"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/71/2025-08-01"

    def formula(person, period, parameters):
        return person("age", period)
