from policyengine_uk.model_api import *
from policyengine_uk.utils.supplied_inputs import is_supplied_input
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependants_counted import (
    housing_claims,
)
from policyengine_uk.variables.household.income._householder_rent import (
    uc_commercial_payer,
)


def household_units(benunit):
    """Group units stably by home. Each person gets their home's start and size."""
    household = benunit.simulation.populations["household"]
    home = benunit.value_from_first_person(household.members_entity_id)
    size = np.bincount(home, minlength=household.count)
    order = np.argsort(home, kind="stable")
    return order, household.project(size.cumsum() - size), household.project(size)


def sum_by_claim(benunit, period, values, local=None):
    """Sum whole contributions, or combine incoming people with local size criteria."""
    person = benunit.members
    claim = person("uc_non_dependant_claim", period)
    order, start, size = household_units(benunit)
    assigned = (claim > 0) & (claim <= size)
    target = order[where(assigned, start + claim - 1, 0)]
    own = 0
    if local is not None:
        # Non-claimants retain their own indicative size criteria.
        assigned &= target != benunit.members_entity_id
        moved = (
            assigned
            & person.benunit.any(person("is_liable_for_household_rent", period))
            & person.benunit("claims_universal_credit", period)
            & person.benunit("is_uc_eligible", period)
        )
        own = benunit.sum(values * (local & ~moved))
    return own + np.bincount(
        target[assigned], values[assigned], minlength=benunit.count
    )


class uc_non_dependant_claim(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit claim counting this non-dependant"
    documentation = (
        "One-based position of the benefit unit in this household, or zero "
        "if none. Each person follows their first eligible treatment. Children "
        "and qualifying young people follow the responsible adult. A supplied "
        "decision that the claimant is responsible takes precedence over "
        "parentage. If two parents go to different claims the model assumes "
        "the earlier unit."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
    )

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        order, start, size = household_units(benunit)
        direct, lodging, separate = housing_claims(benunit, period)
        head = benunit("benunit_contains_household_head", period)
        default = benunit("uc_non_dependants_counted", period)
        history = person("uc_non_dependant_first_treated_by", period)
        other = history == history.possible_values.OTHER_JOINT_OCCUPIERS
        foster = person("is_lha_foster_child", period)
        local = person("is_benefit_unit_non_dependant_for_universal_credit", period)
        outside = person("is_uc_non_dependant_of_household_head", period)
        young = person("is_child_for_universal_credit", period) | person(
            "is_qualifying_young_person_for_universal_credit", period
        )
        payer = uc_commercial_payer(person, period)
        claimant = person("is_uc_assessed_claimant", period)
        child = (
            person("is_child_or_qualifying_young_person_for_universal_credit", period)
            & ~payer
        )
        # Keep the model's fallback for a young person heading a separate
        # unit or one without a recorded responsible adult.
        independent = ~young | (child & (claimant | ~person.benunit.any(claimant)))
        pool = (outside | local | (foster & ~payer)) & independent
        # A claim for a separate bill, such as lodging, keeps its own adults.
        # A renter paying the head cannot count the payee's family (para
        # 9(2)(e)).
        source = benunit.members_entity_id
        keeps_own = local & separate[source]
        claim = np.zeros_like(source)
        best = np.zeros_like(source)
        # Compare one family position at a time across all homes, without
        # forming a population-wide person-by-family matrix.
        for slot in range(size.max(initial=0)):
            unit = order[start + np.minimum(slot, size - 1)]
            same = unit == source
            eligible = direct[unit] & ~(lodging[unit] & head[source])
            eligible &= ~((foster | claimant) & same)
            eligible = where(keeps_own, same, eligible)
            priority = where(other & ~head[unit], 3, where(default[unit], 2, 1))
            choose = pool & (slot < size) & eligible & (priority > best)
            claim[choose] = slot + 1
            best[choose] = priority[choose]

        # Reg 4(4)-(5) and Sch 4 para 9(2)(g). A nominated claimant
        # keeps the child even if the only recorded parent is a
        # non-dependant. The earlier unit breaks a split-parent tie.
        name = (
            "is_responsible_for_child_or_qualifying_young_person_for_universal_credit"
        )
        decision = benunit(name, period)
        nominated = (
            is_supplied_input(benunit, name, period, decision) & decision[source]
        )
        parent = person("is_parent", period)
        other_parent = (
            ~nominated
            & person.benunit.any(parent)
            & ~person.benunit.any(parent & claimant)
        )
        responsible = where(other_parent, parent, claimant)
        first = person.benunit.min(where(responsible & (claim > 0), claim, np.inf))
        return where(child & ~claimant & np.isfinite(first), first, claim)
