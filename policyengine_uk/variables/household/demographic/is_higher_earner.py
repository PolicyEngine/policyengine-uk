from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax_allocation import (
    adjusted_net_income_and_whether_exact,
)
from policyengine_uk.utils.rank_members import rank_members


class is_higher_earner(Variable):
    value_type = bool
    entity = Person
    label = "Whether this person is the higher earner among the claimant and partner"
    documentation = (
        "The claimant or partner with the highest adjusted net income. "
        "It decides who pays the High Income Child Benefit Charge. Between "
        "equal incomes the person entitled to Child Benefit is charged, "
        "because their partner is charged only for an income that exceeds "
        "theirs, so a tie goes to the member who reports Child Benefit. Where "
        "nobody or both report it, the model takes the elder, and between two "
        "of the same age the head of the family. That is the model's own "
        "choice."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"

    def formula(person, period, parameters):
        # The income that CB_HITC works out the charge from, so that both agree.
        held = person("adjusted_net_income", period)
        income, exact = adjusted_net_income_and_whether_exact(
            person, period, parameters(period).gov.hmrc.income_tax
        )
        # Compare whole pence. Equal incomes made up of different amounts can
        # differ by a fraction of a penny as 32-bit sums. Income worked out
        # from the entries (2015-16) keeps the ninths of a penny that a
        # dividend's tax credit adds.
        held_pence = np.rint(held.astype(np.float64) * 100)
        exact_pence = np.round(np.asarray(income, dtype=np.float64) * 100, 2)
        income = np.where(exact, exact_pence, held_pence)
        # ITEPA 2003 s. 681B(3)(b) and (4)(c): neither of two equal incomes
        # exceeds the other, so only the person entitled is liable.
        no_award = person("child_benefit_reported", period) <= 0
        eligible = person("is_claimant_or_partner", period)
        rank = rank_members(
            person, period, eligible, -income, no_award, -person("age", period)
        )
        return rank == 0
