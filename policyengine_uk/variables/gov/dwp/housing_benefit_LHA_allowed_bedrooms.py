from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    child_bedrooms,
)
from policyengine_uk.variables.household.consumption.rent.joint_tenant_in_household_head_household import (
    in_joint_tenants_single_household,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
)


def housing_benefit_other_occupiers(benunit, period, occupier):
    """Count people outside each rent-liable family's own benefit unit.

    Each person contributes their weight in occupier. A resident boarder or
    lodger who pays the householder counts for every joint tenant. Joint
    tenants in one household count each other's family members and the
    non-dependants who normally live with at least one of those families.
    """
    person = benunit.members
    liable = benunit.any(person("is_liable_for_household_rent", period))
    single = in_joint_tenants_single_household(benunit, period)
    boarder_or_lodger = person("pays_rent_to_householder", period)
    outside_liable_families = occupier * ~benunit.project(liable)
    boarders_and_lodgers = benunit.max(
        person.household.sum(outside_liable_families * boarder_or_lodger)
    )
    non_dependants = non_dependants_residing_with(
        benunit,
        period,
        outside_liable_families * ~boarder_or_lodger,
        single_household=single,
    )
    joint_tenants = benunit.max(
        person.household.sum(occupier * benunit.project(single))
    ) - benunit.sum(occupier)
    return where(
        liable,
        boarders_and_lodgers + non_dependants + where(single, joint_tenants, 0),
        0,
    )


class housing_benefit_LHA_allowed_bedrooms(Variable):
    value_type = float
    entity = BenUnit
    label = "Bedrooms in the Housing Benefit size criteria"
    documentation = (
        "Housing Benefit size criteria over the claim's occupiers: one "
        "bedroom for each couple, one for each other occupier aged 16 or "
        "over, the children's bedrooms, pairing children across all the "
        "occupiers, and the additional bedrooms for overnight care and "
        "qualifying parents or carers (see "
        "housing_benefit_LHA_additional_bedrooms). Occupiers are everyone "
        "who lives in the dwelling as their home except a joint tenant "
        "outside the claimant's household. A family liable for the rent "
        "counts its own members, resident boarders and lodgers, and "
        "non-dependants who normally reside with it. Joint tenants who "
        "form a single household also count each other's families and the "
        "non-dependants who normally reside with any of those families. A "
        "boarder's or lodger's own claim counts their own family. A child "
        "placed with the claimant or partner as a foster child or for "
        "adoption counts as an occupier only on another claimant's claim "
        "where that claim includes the child's family. "
        "Couples and children who cannot share a bedroom are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/21",
    )

    def formula(benunit, period, parameters):
        # HB Regs 2006 reg 13D(3) with "occupiers" as defined in 13D(12).
        person = benunit.members
        age = person("age", period)
        claimant_or_partner = person("is_claimant_or_partner", period)
        # Regulation 21(3) applies to placements with the claimant or partner.
        placed = person("is_child_or_young_person_placed_with_family", period)

        def occupiers_total(values):
            own = benunit.sum(values & ~placed)
            return own + housing_benefit_other_occupiers(benunit, period, values)

        # Regulation 13D(3)(a) gives an ordinary couple one bedroom.
        # A family counts as a couple only where both members are present and
        # it is a couple (is_couple), so the halves always pair.
        couple = (person.benunit.sum(claimant_or_partner) == 2) & person.benunit(
            "is_couple", period
        )
        adult_units = (
            occupiers_total(claimant_or_partner)
            - occupiers_total(claimant_or_partner & couple) / 2
        )
        # Regulation 13D(3)(b) gives another person who is not a child one bedroom.
        other_adults = occupiers_total((age >= 16) & ~claimant_or_partner)
        # 13D(3)(c)-(e): the occupiers' children, the claimant's own and
        # other families', share rooms with each other.
        under_16 = age < 16
        male = person("is_male", period)
        under_10 = age < 10
        rooms_for_children = child_bedrooms(
            occupiers_total(under_10 & male),
            occupiers_total(~under_10 & under_16 & male),
            occupiers_total(under_10 & ~male),
            occupiers_total(~under_10 & under_16 & ~male),
        )
        # 13D(3A) and (3B): additional bedrooms.
        additional = benunit("housing_benefit_LHA_additional_bedrooms", period)
        return max_(adult_units, 1) + other_adults + rooms_for_children + additional
