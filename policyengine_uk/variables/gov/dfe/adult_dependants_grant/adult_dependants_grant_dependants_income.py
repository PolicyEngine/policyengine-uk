from policyengine_uk.model_api import *


class adult_dependants_grant_dependants_income(Variable):
    value_type = float
    entity = Person
    label = "Combined dependant and partner income for Adult Dependants' Grant"
    documentation = (
        "For a care leaver, enter the partner's and adult dependants' prior-year "
        "residual income plus dependent children's net income. Other students "
        "can enter this total as adult_dependants_grant_household_income. "
        "Both default to the same estimate for the calculation year."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47/2026-08-01"

    def formula(person, period, parameters):
        return person("student_support_dependants_income", period)
