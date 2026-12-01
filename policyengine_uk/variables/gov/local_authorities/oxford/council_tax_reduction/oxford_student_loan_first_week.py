from policyengine_uk.model_api import *


class oxford_student_loan_first_week(Variable):
    value_type = int
    entity = Person
    label = "First Oxford Council Tax Reduction week with loan income"
    documentation = (
        "First week of the modelled year in which Oxford assesses this loan. "
        "Use 1 for the first week."
    )
    definition_period = YEAR
    default_value = 1
    reference = "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3#annex8"
