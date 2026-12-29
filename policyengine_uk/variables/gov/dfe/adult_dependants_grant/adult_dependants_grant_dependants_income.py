from policyengine_uk.model_api import *


class adult_dependants_grant_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Combined dependant and partner income for Adult Dependants' Grant"
    documentation = (
        "Enter prior-year residual income of the partner and adult dependants plus "
        "dependent children's net income. By default the same regulation 47 "
        "assessment applies to care leavers and other students."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47/2026-08-01"

    def formula(person, period, parameters):
        return person("student_support_dependants_income", period)
