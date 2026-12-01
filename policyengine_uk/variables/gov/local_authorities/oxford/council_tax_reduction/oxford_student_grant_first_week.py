from policyengine_uk.model_api import *


class oxford_student_grant_first_week(Variable):
    value_type = int
    entity = Person
    label = "First Oxford Council Tax Reduction week with grant income"
    documentation = (
        "First week of the modelled year in which Oxford assesses the grants. "
        "The model uses the start of the study period unless specified."
    )
    definition_period = YEAR

    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8"

    def formula(person, period, parameters):
        return person("oxford_student_loan_first_week", period)
