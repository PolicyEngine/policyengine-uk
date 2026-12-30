"""The childcare charges that Universal Credit's childcare element covers."""

import numpy as np
from policyengine_core.model_api import max_

from policyengine_uk.utils.capital_valuation import exact_amount
from policyengine_uk.utils.state_pension import SEPTEMBER_STATUS, split_amount_rows
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.utils.uc_september import APRIL_TO_AUGUST
from policyengine_uk.variables.household.demographic.is_before_first_september_following_16th_birthday import (
    is_before_first_september_following_16th_birthday,
)


def possible_partner(person, period):
    """Members too old to be anybody's dependant whom the model doesn't take to be
    the claimant or partner, while nobody has entered who they are.

    A member 20 or more years younger than the claimant is presumed to be a grown
    child, though they can be the partner. A family unit holds nobody else of that
    age, so their childcare costs stay in until is_claimant_or_partner is entered.
    That includes a third adult, who belongs in a family unit of their own.
    """
    role = person("is_claimant_or_partner", period)
    if is_supplied_input(person, "is_claimant_or_partner", period, role):
        return np.zeros(person.count, dtype=bool)
    presumed = person.simulation.tax_benefit_system.parameters(
        period
    ).household.demographic.benefit_unit.presumed_child
    return ~role & (person("age", period) >= presumed.age_limit)


def uc_childcare_charges(benunit, period, *, reconstruct_pennies=False):
    """The year's charges for children the claimants are responsible for.

    UC Regs 2013 reg. 33(1)(a) (NI: SR 2016/216 reg. 34(1)(b)) covers a child
    and a qualifying young person before the 1 September after their 16th
    birthday, "for whom the claimant is responsible". The looked-after
    input must reflect the exceptions in reg. 4A. Return annualised charges
    before and from September, spread evenly. Claimant and partner
    costs count only if the family has an eligible child, and so do those
    of a possible partner.
    """
    person = benunit.members
    # Preserve UC arithmetic at exact exhaustion. Only the Scottish weekly
    # deduction reconstructs penny inputs before rounding.
    expenses = person("childcare_expenses", period)
    if reconstruct_pennies:
        expenses = exact_amount(expenses)
    charges = max_(expenses, 0)
    claimant = person("is_uc_assessed_claimant", period)
    before_september = person(SEPTEMBER_STATUS, period)
    supplied = split_amount_rows(person, SEPTEMBER_STATUS, period, before_september)
    if not supplied.all():
        # Only fill missing rows, leaving an explicit false in force.
        before_september = before_september | (
            ~supplied
            & is_before_first_september_following_16th_birthday.formula(
                person, period, None
            )
        )
    child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~person("is_uc_claimant", period)
        & (person("is_child_for_universal_credit", period) | before_september)
    )
    # A claimant-only record can supply the eligible child count directly.
    # Where dependants are present, the cap count can include older ones.
    count_only = benunit.all(claimant) & (
        benunit("uc_childcare_element_eligible_children", period) > 0
    )
    adult = claimant | possible_partner(person, period)

    def total(eligible):
        has_child = benunit.any(eligible) | count_only
        parent_costs = adult & benunit.project(has_child)
        return benunit.sum(charges * (parent_costs | eligible))

    months = person("uc_pre_september_periods", period)
    eligible = child & (months > 0)
    early = total(eligible)
    crossing = months == APRIL_TO_AUGUST
    if not crossing.any():
        return np.broadcast_to(early, (2, benunit.count))
    return np.stack([early, total(eligible & ~crossing)])
