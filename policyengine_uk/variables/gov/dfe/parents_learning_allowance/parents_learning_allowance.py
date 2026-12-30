from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import after_childcare


class parents_learning_allowance(Variable):
    value_type = float
    entity = Person
    label = "Parents' Learning Allowance"
    documentation = (
        "Student Finance England Parents' Learning Allowance for students with dependent children. "
        "Before 2019/20 the allowance absorbs the excess dependants' income left after "
        "Adult Dependants' Grant and Childcare Grant, pound for pound. "
        "From 2019/20 the maximum falls by 50p per pound above a separate threshold. A reduced "
        "allowance of less than £50 is paid as £50, and nothing is paid above the income limit "
        "(Education (Student Support) Regulations 2011 reg 47(3A) to (3B) and (6)). What is left of the student's "
        "contribution from a high household income then reduces it to no less than £50 (reg 103(c)). The protection for students "
        "who began before August 2019 (reg 47(3C)) is not modelled."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    defined_for = "parents_learning_allowance_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.parents_learning_allowance
        before_contribution = person(
            "parents_learning_allowance_before_contribution", period
        )
        contribution_left = after_childcare(
            person, period, person("student_support_contribution", period)
        )
        return max_(
            min_(before_contribution, p.minimum),
            before_contribution - contribution_left,
        )
