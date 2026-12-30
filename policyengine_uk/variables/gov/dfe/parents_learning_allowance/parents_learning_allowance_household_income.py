from policyengine_uk.model_api import *


class parents_learning_allowance_household_income(Variable):
    value_type = float
    entity = Person
    label = "Dependants' income for Parents' Learning Allowance"
    documentation = (
        "Income of the student's partner, adult dependants and children used for the Parents' Learning Allowance "
        "assessment. This can be set explicitly in simulations. The student's own income does not count."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    set_input = set_input_dispatch_by_period

    def formula(person, period, parameters):
        return person("student_support_dependants_income", period)
