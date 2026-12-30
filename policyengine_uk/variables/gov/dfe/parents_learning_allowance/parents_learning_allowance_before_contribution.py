from policyengine_uk.model_api import *
from policyengine_uk.utils.dependants_grants import grant_terms
from policyengine_uk.utils.single_precision import exact_amount


class parents_learning_allowance_before_contribution(Variable):
    value_type = float
    entity = Person
    label = "Parents' Learning Allowance before contribution"
    definition_period = YEAR
    unit = GBP
    defined_for = "parents_learning_allowance_eligible"
    reference = "https://www.legislation.gov.uk/uksi/2011/1986/regulation/47"

    def formula(person, period, parameters):
        p = parameters(period).gov.dfe.parents_learning_allowance
        maximum, threshold, _ = grant_terms(person, period, parameters, learning=True)
        income = exact_amount(
            person("parents_learning_allowance_household_income", period)
        )
        reduction = p.reduction_rate * max_(0, income - threshold)
        reduced = np.round(maximum - reduction, 4)
        # Reg 47(6): £0.01 or more but less than £50 is paid as £50.
        minimum = min_(p.minimum, maximum)
        return where(reduced >= 0.01, max_(reduced, minimum), 0)
