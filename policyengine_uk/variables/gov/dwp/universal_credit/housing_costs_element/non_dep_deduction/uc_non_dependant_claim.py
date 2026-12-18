from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependants_counted import (
    claim_home,
    housing_claims,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    uc_commercial_payer,
)


def household_units(benunit, period):
    """Group units stably by home. Each person gets their home's start and size."""
    home = claim_home(benunit, period)
    size = np.bincount(home)
    order = np.argsort(home, kind="stable")
    member_home = benunit.project(home)
    return order, (size.cumsum() - size)[member_home], size[member_home]


def claim_target(benunit, period):
    """Map each position to a benefit unit index, or -1 for no claim."""
    claim = benunit.members("uc_non_dependant_claim", period)
    order, start, size = household_units(benunit, period)
    valid = (claim > 0) & (claim <= size)
    target = np.full_like(claim, -1)
    target[valid] = order[start[valid] + claim[valid] - 1]
    return target


def child_responsibility(person, period):
    """Pair each group of children with the adults responsible for them."""
    claimant = person("is_uc_assessed_claimant", period)
    parent = person("is_parent", period)
    # Reg 4. Use the claimant and partner unless only other adults are
    # marked as parents. A placement for adoption identifies the adopter
    # as the claimant or partner even in that case (reg 4A(1)(c)).
    other_parent = person.benunit.any(parent) & ~person.benunit.any(parent & claimant)
    placed = person("is_placed_for_adoption", period)
    yield ~placed, where(other_parent, parent, claimant)
    if placed.any():
        yield placed, claimant


def sum_by_claim(benunit, period, values, local=None):
    """Sum whole contributions, or combine incoming people with local size criteria."""
    person = benunit.members
    target = claim_target(benunit, period)
    assigned = target >= 0
    own = 0
    if local is not None:
        # A renter's own children count under para 9(1)(b) without a
        # non-dependant position. Other adults need a claim. Non-claimants
        # retain their own indicative size criteria.
        same = target == benunit.members_entity_id
        child = person(
            "is_child_or_qualifying_young_person_for_universal_credit", period
        )
        renter = (
            (
                person.benunit.any(person("is_liable_for_household_rent", period))
                | person.benunit("benunit_is_rent_liable", period)
            )
            & person.benunit("claims_universal_credit", period)
            & person.benunit("is_uc_eligible", period)
        )
        keep = ~renter | same | (~assigned & child)
        own = benunit.sum(values * (local & keep))
        assigned &= ~same
    return own + np.bincount(
        target[assigned], values[assigned], minlength=benunit.count
    )


class uc_non_dependant_claim(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit claim counting this non-dependant"
    documentation = (
        "One-based position of the benefit unit in this household. Zero or "
        "a position beyond the last unit means no non-dependant claim. "
        "Each person follows their first eligible treatment. Children "
        "and qualifying young people follow the responsible adult. If two "
        "parents go to different claims the model assumes the earlier unit."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4A",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
    )

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        order, start, size = household_units(benunit, period)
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
        source = benunit.members_entity_id
        # Para 9(2)(e). Treat the head, their partner and resident close
        # relatives as the payee's household, however relatives are recorded.
        payee_household = (
            person("is_resolved_household_head", period)
            | (head[source] & claimant)
            | close_relative_of_householder(person, period)
        )
        keeps_own = local & separate[source]
        claim = np.zeros_like(source)
        best = np.zeros_like(source)
        # Compare one family position at a time across all homes, without
        # forming a population-wide person-by-family matrix.
        for slot in range(size.max(initial=0)):
            unit = order[start + np.minimum(slot, size - 1)]
            same = unit == source
            eligible = direct[unit] & ~(lodging[unit] & payee_household)
            eligible &= ~((foster | claimant) & same)
            eligible = where(keeps_own, same, eligible)
            priority = where(other & ~head[unit], 3, where(default[unit], 2, 1))
            choose = pool & (slot < size) & eligible & (priority > best)
            claim[choose] = slot + 1
            best[choose] = priority[choose]

        # Para 9(2)(g). The earlier unit breaks a split-parent tie.
        for children, responsible in child_responsibility(person, period):
            first = person.benunit.min(where(responsible & (claim > 0), claim, np.inf))
            claim = where(
                child & ~claimant & children & np.isfinite(first), first, claim
            )
        return claim
