from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import grant_terms
from policyengine_uk.utils.single_precision import exact_amount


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
        before_contribution, minimum = learning_allowance_terms(
            person, period, parameters
        )
        contribution_left = max_(
            0,
            person("student_support_contribution", period)
            - person("adult_dependants_grant_before_contribution", period)
            - person("childcare_grant_before_contribution", period),
        )
        return max_(
            min_(before_contribution, minimum), before_contribution - contribution_left
        )


def learning_allowance_terms(person, period, parameters):
    """Regulation 47 amount and the part protected by regulation 103(c)."""
    p = parameters(period).gov.dfe.parents_learning_allowance
    maximum, threshold, _ = grant_terms(person, period, parameters, learning=True)
    income = exact_amount(person("parents_learning_allowance_household_income", period))
    reduction = p.reduction_rate * max_(0, income - threshold)
    reduced = np.round(maximum - reduction, 4)
    # Reg 47(6): £0.01 or more but less than £50 is paid as £50.
    minimum = min_(p.minimum, maximum)
    return where(reduced >= 0.01, max_(reduced, minimum), 0), minimum
