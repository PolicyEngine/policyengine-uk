from policyengine_uk.model_api import *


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
    renting = benunit("benunit_is_renting", period)
    # Keep indicative size and deduction calculations in owner-occupied
    # homes, but an owner cannot take a tenant's non-dependants.
    has_tenant = person.household.any(benunit.project(liable & renting))
    direct = liable & claims & (renting | ~benunit.any(has_tenant))
    lodging = benunit.any(listed & person("pays_rent_to_householder", period))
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
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/1/paragraph/3",
    )

    def formula(benunit, period, parameters):
        claims, _, _ = housing_claims(benunit, period)
        head = benunit("benunit_contains_household_head", period)
        key = where(claims, where(head, -1, np.arange(benunit.count)), np.inf)
        first = benunit.members.household.min(benunit.project(key))
        return claims & (key == benunit.value_from_first_person(first))
