from policyengine_uk.model_api import *
from policyengine_uk.utils.rank_members import rank_members


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Whether this person is the highest earner in a family"
    documentation = (
        "The member of the benefit unit with the highest adjusted net income. "
        "is_liable_for_child_benefit_charge decides who pays the High Income "
        "Child Benefit Charge, and breaks ties in the same way. Between equal "
        "incomes the person entitled to Child Benefit is charged, because "
        "their partner is charged only for an income that exceeds theirs, so "
        "a tie goes to the member who reports Child Benefit. Where "
        "nobody or both report it, the model takes the elder, and between two "
        "of the same age the head of the family. That is the model's own "
        "choice."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"

    def formula(person, period, parameters):
        # Compare whole pence. Equal incomes made up of different amounts can
        # differ by a fraction of a penny as 32-bit sums.
        income = np.rint(person("adjusted_net_income", period).astype(np.float64) * 100)
        # ITEPA 2003 s. 681B(3)(b) and (4)(c): neither of two equal incomes
        # exceeds the other, so only the person entitled is liable.
        no_award = person("child_benefit_reported", period) <= 0
        everyone = np.ones(person.count, dtype=bool)
        rank = rank_members(
            person, period, everyone, -income, no_award, -person("age", period)
        )
        return rank == 0
