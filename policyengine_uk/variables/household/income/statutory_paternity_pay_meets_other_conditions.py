from policyengine_uk.model_api import *


class statutory_paternity_pay_meets_other_conditions(Variable):
    label = "Statutory Paternity Pay meets other conditions"
    entity = Person
    definition_period = YEAR
    value_type = bool
    default_value = True
    reference = "https://www.legislation.gov.uk/ukpga/1992/4/section/171ZA"
    documentation = "Whether the person meets the other statutory claim conditions, including any that concern their employer, evidence or notice. Defaults to true for supplied claim facts."
