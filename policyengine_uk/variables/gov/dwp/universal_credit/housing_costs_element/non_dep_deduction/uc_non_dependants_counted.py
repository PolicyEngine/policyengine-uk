from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    uc_disallowed_householder_rent,
)


def claim_home(benunit, period):
    """Use the claimant's home even if a child is temporarily away (para 11)."""
    household = benunit.simulation.populations["household"]
    member_home = household.members_entity_id
    claimant = benunit.members("is_uc_assessed_claimant", period)
    # With no claimant, or claimants in two homes, use household order.
    candidates = claimant | ~benunit.project(benunit.any(claimant))
    home = np.full(benunit.count, household.count, dtype=int)
    np.minimum.at(home, benunit.members_entity_id[candidates], member_home[candidates])
    return home


def housing_claims(benunit, period):
    """Which families can claim for the common tenancy, which pay the
    householder, and which can claim only for a separate bill."""
    person = benunit.members
    listed = person("is_uc_assessed_claimant", period) | person(
        "is_child_or_qualifying_young_person_for_universal_credit", period
    )
    liable = benunit.any(listed & person("is_liable_for_household_rent", period))
    claims = (
        benunit("uc_householder_rent_is_allowed", period)
        & benunit("is_uc_eligible", period)
        & benunit("claims_universal_credit", period)
        & benunit("would_claim_uc_housing_costs_element", period)
        & ~benunit("in_specified_or_temporary_accommodation", period)
    )
    # Para 11. When a family spans two homes, use the same home for
    # tenure as for the claim. Otherwise keep the family's own tenure.
    home = claim_home(benunit, period)
    household = benunit.simulation.populations["household"]
    split = benunit.any(household.members_entity_id != benunit.project(home))
    renting = where(
        split,
        household("is_renting", period)[home],
        benunit("benunit_is_renting", period),
    )
    # Keep indicative size and deduction calculations in owner-occupied
    # homes, but an owner cannot take a tenant's non-dependants.
    has_tenant = np.bincount(home, weights=liable & renting) > 0
    direct = liable & claims & (renting | ~has_tenant[home])
    # Sch 2 para 5. A barred payment creates no lodging liability under
    # Sch 4 para 9(2)(e). The external tenancy still counts.
    lodging = benunit.any(
        listed
        & person("pays_rent_to_householder", period)
        & ~uc_disallowed_householder_rent(person, period)
    )
    separate = (
        claims
        & ~direct
        & ~benunit("benunit_contains_household_head", period)
        & benunit("benunit_is_rent_liable", period)
    )
    return direct, lodging, separate


class uc_non_dependants_counted(Variable):
    value_type = bool
    entity = BenUnit
    label = "Default Universal Credit claim for shared non-dependants"
    documentation = (
        "The model assumes the eligible household head's family comes first, "
        "then the remaining eligible tenants in input order. The actual "
        "choice for each person is uc_non_dependant_claim. A nil award "
        "does not rule out a claim."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/2/paragraph/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3",
    )

    def formula(benunit, period, parameters):
        claims, _, _ = housing_claims(benunit, period)
        head = benunit("benunit_contains_household_head", period)
        key = where(claims, where(head, -1, np.arange(benunit.count)), np.inf)
        home = claim_home(benunit, period)
        first = np.full(benunit.simulation.populations["household"].count, np.inf)
        np.minimum.at(first, home, key)
        return claims & (key == first[home])
