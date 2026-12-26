from policyengine_uk.model_api import *


class student_loan_repaid_through_tax_return(Variable):
    value_type = bool
    entity = Person
    label = "Not on the base: read by nothing"
    definition_period = YEAR
