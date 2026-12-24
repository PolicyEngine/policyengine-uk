from policyengine_uk.model_api import *
from policyengine_uk.utils.single_precision import exact_amount


class parents_learning_allowance(Variable):
    value_type = float
    entity = Person
    label = "Parents' Learning Allowance"
    documentation = (
        "Student Finance England Parents' Learning Allowance for students with dependent children. "
        "The maximum is reduced by 50p for each pound of the dependants' income above a threshold, a reduced "
        "allowance of less than £50 is paid as £50, and nothing is paid above the income limit "
        "(Education (Student Support) Regulations 2011 reg 47(3A) to (3B) and (6)). The protection for students "
        "who began before August 2019 (reg 47(3C)) is not modelled."
    )
    definition_period = YEAR
    quantity_type = FLOW
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"
    defined_for = "parents_learning_allowance_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.parents_learning_allowance
        income = exact_amount(
            person("parents_learning_allowance_household_income", period)
        )
        reduction = p.reduction_rate * max_(0, income - p.reduction_threshold)
        reduced = np.round(p.maximum - reduction, 4)
        # Reg 47(6): £0.01 or more but less than £50 is paid as £50.
        return where(reduced >= 0.01, max_(reduced, min_(p.minimum, p.maximum)), 0)
