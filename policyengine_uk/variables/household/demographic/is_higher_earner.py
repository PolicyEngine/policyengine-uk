from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Whether this person is the highest earner in a family"
    documentation = (
        "The member of the benefit unit with the highest adjusted net income. "
        "A tie goes to the elder, and between two of the same age to the head "
        "of the family."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        income = person("adjusted_net_income", period)
        # Age is its own key. Scaled down and added to income, it is lost in
        # 32-bit rounding once income reaches a few hundred pounds.
        everyone = np.ones(person.count, dtype=bool)
        no_award = person("child_benefit_reported", period) <= 0
        rank = rank_members(
            person, period, everyone, -income, no_award, -person("age", period)
        )
        return rank == 0
