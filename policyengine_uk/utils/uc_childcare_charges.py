"""The childcare charges that Universal Credit's childcare element covers."""

from policyengine_core.model_api import max_

from policyengine_uk.utils.capital_valuation import exact_amount


def uc_childcare_charges(benunit, period, *, reconstruct_pennies=False):
    """The year's charges for children the claimants are responsible for.

    UC Regs 2013 reg. 33(1)(a) (NI: SR 2016/216 reg. 34(1)(b)) covers a child
    and a qualifying young person before the 1 September after their 16th
    birthday, "for whom the claimant is responsible". The looked-after
    input must reflect the exceptions in reg. 4A. The annual model counts
    the whole tax year in which that September falls. Claimant and partner
    costs count only if the family has an eligible child.
    """
    person = benunit.members
    # Preserve UC arithmetic at exact exhaustion. Only the Scottish weekly
    # deduction reconstructs penny inputs before rounding.
    expenses = person("childcare_expenses", period)
    if reconstruct_pennies:
        expenses = exact_amount(expenses)
    charges = max_(expenses, 0)
    claimant = person("is_uc_assessed_claimant", period)
    child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~person("is_uc_claimant", period)
        & (
            person("is_child_for_universal_credit", period)
            | person("is_before_first_september_following_16th_birthday", period)
        )
    )
    # A claimant-only record can supply the eligible child count directly.
    # Where dependants are present, the cap count can include older ones.
    count_only = benunit.all(claimant) & (
        benunit("uc_childcare_element_eligible_children", period) > 0
    )
    has_child = benunit.any(child) | count_only
    parent_costs = claimant & benunit.project(has_child)
    return benunit.sum(charges * (parent_costs | child))
