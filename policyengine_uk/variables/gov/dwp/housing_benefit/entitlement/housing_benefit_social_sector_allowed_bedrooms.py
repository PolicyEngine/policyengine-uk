from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import child_bedrooms
from policyengine_uk.variables.gov.dwp.social_sector_size_criteria._size_criteria import (
    is_in_northern_ireland,
)


class housing_benefit_social_sector_allowed_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Bedrooms in the Housing Benefit social sector size criteria"
    documentation = (
        "Use the Housing Benefit bedroom entitlement for a sole tenant. "
        "For joint tenants, count occupiers of the whole dwelling, including "
        "other joint tenants, and pair their children across the dwelling. "
        "The model uses its existing rent-sharing and placement facts. "
        "Supply this value when the authority's count differs, for example "
        "for a qualifying absent member of the armed forces or an extra "
        "room for disability."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/B13",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/B14",
    )

    def formula(benunit, period, parameters):
        p = parameters(f"{period.start.year}-04-30").gov.dwp.social_sector_size_criteria
        return bedrooms_with_joint_care_rule(
            benunit, period, joint_care_rule(is_in_northern_ireland(benunit, period), p)
        )


def joint_care_rule(northern_ireland, rates):
    return where(
        northern_ireland, rates.hb_joint_care_rule_in_ni, rates.hb_joint_care_rule_in_gb
    )


def bedrooms_with_joint_care_rule(benunit, period, care_rule):
    person = benunit.members
    liable = person("is_liable_for_household_rent", period)
    liable_family = person.benunit.any(liable)
    joint = benunit.any(liable) & (
        benunit.value_from_first_person(person.household.sum(liable))
        > benunit.sum(liable)
    )
    sole_rooms = benunit("housing_benefit_LHA_allowed_bedrooms", period)
    if not joint.any():
        return sole_rooms

    placed = person("is_child_or_young_person_placed_with_family", period)
    occupies = ~(liable_family & placed)

    def count(people):
        return benunit.value_from_first_person(person.household.sum(people))

    age = person("age", period)
    claimant = person("is_claimant_or_partner", period)
    in_couple = (person.benunit.sum(claimant) == 2) & person.benunit(
        "is_couple", period
    )
    adults = count(occupies & (claimant | (age >= 16)))
    couple_halves = count(occupies & claimant & in_couple) / 2
    child = occupies & ~claimant & (age < 16)
    male = person("is_male", period)
    under_10 = age < 10
    children = child_bedrooms(
        count(child & under_10 & male),
        count(child & ~under_10 & male),
        count(child & under_10 & ~male),
        count(child & ~under_10 & ~male),
    )

    overnight = person("meets_lha_overnight_care_condition", period)
    care_for_tenant = person.benunit.any(overnight & claimant)
    care_for_other = count(overnight & ~(liable_family & claimant)) > 0
    foster = person.benunit("is_housing_benefit_qualifying_parent_or_carer", period)

    # Before the current grouping, the rules allowed one overnight care
    # bedroom for each joint tenant family.
    family_representative = (
        person.get_rank(person.benunit, -age, condition=claimant) == 0
    )
    tenant_carers = count(liable_family & family_representative & care_for_tenant)
    carers = count(liable_family & family_representative & foster)
    own_care = benunit.any(overnight & claimant)
    grouped_care = (own_care | care_for_other).astype(int) + (
        tenant_carers > own_care
    ).astype(int)
    additions = select(
        [care_rule == 0, care_rule == 1],
        [
            benunit("housing_benefit_LHA_additional_bedrooms", period),
            tenant_carers + carers,
        ],
        default=grouped_care + carers,
    )
    return where(joint, adults - couple_halves + children + additions, sole_rooms)
