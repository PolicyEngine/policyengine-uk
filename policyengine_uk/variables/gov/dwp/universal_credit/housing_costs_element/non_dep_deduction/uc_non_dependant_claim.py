from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependants_counted import (
    uc_non_dependant_claim_candidates,
)


def sum_by_uc_non_dependant_claim(benunit, claim, weights=None):
    """Sum person-level weights for each assigned claim, skipping position zero."""
    return np.bincount(claim, weights=weights, minlength=benunit.count + 1)[1:]


def assigned_from_renter_family(person, period, claim):
    """Whether the assignment replaces the source renter's own route."""
    rents_household = person.benunit.any(person("is_liable_for_household_rent", period))
    return (claim > 0) & rents_household


def uc_other_family_non_dependants(person, period):
    """Outside non-dependants of the household's rent sharers."""
    # The liability flags identify the rent sharers even at zero rent.
    liable_family = person.benunit.any(person("is_liable_for_household_rent", period))
    return person("is_uc_non_dependant_of_household_head", period) & ~liable_family


def uc_non_dependant_child_claim(person, period, claim):
    """Route a non-renting family's child with an assigned claimant or partner."""
    claimant_or_partner = person("is_claimant_or_partner", period)
    responsible_child = (
        person("is_child_or_qualifying_young_person_for_universal_credit", period)
        & ~claimant_or_partner
    )
    # Sch 4 para 9(2)(g) ties the child to someone in the renter's extended
    # benefit unit. If a couple goes to two claims, use the lower position.
    # The legislation and ADM give no order for that case.
    parent_claim = person.benunit.min(
        where(claimant_or_partner & (claim > 0), claim, np.inf)
    )
    return where(
        responsible_child
        & uc_other_family_non_dependants(person, period)
        & (claim == 0)
        & np.isfinite(parent_claim),
        parent_claim,
        0,
    ).astype(int)


class uc_non_dependant_claim(Variable):
    value_type = int
    entity = Person
    label = "Universal Credit claim that counts this non-dependant"
    documentation = (
        "The position of the benefit unit that counts this non-dependant, "
        "starting at one. Zero means no household rent sharer's claim counts "
        "them through this route. Candidates are eligible Universal Credit "
        "claims in rental tenure with household-rent liability and "
        "would_claim_uc_housing_costs_element set, outside specified or "
        "temporary accommodation. These criteria apply even if the "
        "calculated element is zero. An ordinary adult follows the first "
        "treatment input or the model's default claim order. An older foster child "
        "who falls outside the qualifying young person definition follows "
        "the same input among claims other than the foster family's "
        "(paragraph 9(2)(c) and (f))."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"

    def formula(person, period, parameters):
        benunit = person.simulation.populations["benunit"]
        position = benunit.project(np.arange(1, benunit.count + 1))
        counted = person.benunit("uc_non_dependants_counted", period)
        candidates = benunit.project(uc_non_dependant_claim_candidates(benunit, period))
        head_family = person.benunit("benunit_contains_household_head", period)

        def first_position(candidate):
            missing = benunit.count + 1
            first = person.household.min(where(candidate, position, missing))
            return where(first == missing, 0, first)

        default = first_position(counted)
        first_sharer = first_position(candidates & ~head_family)
        first_treatment = person("uc_non_dependant_first_treated_by", period)
        # A head's claim takes the default position whenever it is a candidate.
        preferred = where(
            first_treatment == first_treatment.possible_values.OTHER_JOINT_OCCUPIERS,
            first_sharer,
            default,
        )
        destination = where(preferred > 0, preferred, default)

        in_unit = person("is_benefit_unit_non_dependant_for_universal_credit", period)
        other_family = uc_other_family_non_dependants(person, period)
        # Keep a lodger's or boarder's own claimant's treatment of their family.
        own_claim = (
            person.benunit("benunit_is_rent_liable", period)
            & person.benunit("is_uc_eligible", period)
            & person.benunit("claims_universal_credit", period)
        )
        rents_from_householder = person.benunit.any(
            person("pays_rent_to_householder", period)
        )
        non_dependant = other_family | (in_unit & ~(own_claim & rents_from_householder))
        # Para 9(2)(b): is_liable_for_household_rent already excludes the
        # renter's own reg 3(3) partner as a member of the liable couple.
        # A reg 3(3) partner of a non-renter can count as a non-dependant.
        can_count = ~(
            person("is_child_for_universal_credit", period)
            | person("is_qualifying_young_person_for_universal_credit", period)
            | person("is_liable_for_household_rent", period)
            | person("is_resolved_household_head", period)
            | person("pays_rent_to_householder", period)
        )
        foster_child = person("is_lha_foster_child", period)
        # Paragraph 9(2)(c) excludes the foster parent's claim. If that claim
        # comes first, every remaining candidate is a sharer, or the head's
        # family is ineligible to count the household's non-dependants.
        foster_destination = where(
            default != position, default, first_position(candidates & ~counted)
        )
        next_sharer = first_position(
            candidates & ~head_family & (position != first_sharer)
        )
        foster_sharer = where(first_sharer != position, first_sharer, next_sharer)
        foster_preferred = where(
            first_treatment == first_treatment.possible_values.OTHER_JOINT_OCCUPIERS,
            foster_sharer,
            foster_destination,
        )
        foster_claim = where(foster_preferred > 0, foster_preferred, foster_destination)
        return where(
            can_count,
            where(foster_child, foster_claim, where(non_dependant, destination, 0)),
            0,
        )
