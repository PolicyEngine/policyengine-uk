from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    child_bedrooms,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
    outside_joint_occupiers,
)


def housing_benefit_occupiers(benunit, period, occupiers, own_occupiers):
    """Count a subset of the people occupying each claimant's dwelling."""
    person = benunit.members
    outside = outside_joint_occupiers(benunit, period)
    in_unit_non_dependant = ~outside & person(
        "is_benefit_unit_non_dependant_for_legacy_benefits", period
    )
    liable = person("is_liable_for_household_rent", period)
    liable_family = person.benunit.any(liable)
    outside = outside & ~liable_family
    boarder_or_lodger = person("pays_rent_to_householder", period)
    commercial_occupiers = benunit.max(
        person.household.sum(occupiers & outside & boarder_or_lodger)
    )
    resident_occupiers = non_dependants_residing_with(
        benunit,
        period,
        occupiers & (in_unit_non_dependant | (outside & ~boarder_or_lodger)),
    )
    own = benunit.sum(own_occupiers & ~in_unit_non_dependant)
    return where(
        benunit.any(liable),
        own + commercial_occupiers + resident_occupiers,
        benunit.sum(own_occupiers),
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
        "outside the claimant's household. For the household head's family "
        "or a sharer's, that includes its statutory family, commercial "
        "occupiers and the other residents assigned to its dwelling by "
        "non_dependant_normally_resides_with. The input also covers adult "
        "relatives in the joint occupiers' model benefit units. A "
        "boarder's or lodger's own claim counts only their own family. A "
        "child or young person placed with the claimant or partner as a "
        "foster child or for adoption does not occupy the claimant's "
        "dwelling, so the claimant's own claim leaves them out; a child "
        "placed with a non-dependant, boarder or lodger occupies the "
        "claimant's dwelling and counts in the claimant's size criteria. "
        "Couples and children who cannot share a bedroom are not modelled."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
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
        # HB Regs 2006 reg 21(3): a child or young person placed with the
        # claimant or partner as a foster child or for adoption does not
        # occupy the claimant's dwelling. Every limb names a placement "with
        # the claimant or his partner", so a child placed with a
        # non-dependant, boarder or lodger is one of the persons who occupy
        # the claimant's dwelling as their home (13D(12)) and counts in the
        # claimant's size criteria, while the carer's own claim leaves them
        # out.
        placed = person("is_child_or_young_person_placed_with_family", period)

        # A non-dependant shared by joint tenants counts in each one's size
        # criteria (LHA Guidance Manual para 2.110); one who lives with one
        # joint tenant only counts for that tenant alone (para 2.093, example
        # 2). See housing_benefit_occupiers.
        def occupiers_total(values):
            return housing_benefit_occupiers(benunit, period, values, values & ~placed)

        # 13D(3)(zb), (a): one bedroom for each couple or single claimant. A
        # family counts as a couple only where both members are present and
        # it is a couple (is_couple), so the halves always pair.
        couple = (person.benunit.sum(claimant_or_partner) == 2) & person.benunit(
            "is_couple", period
        )
        adult_units = (
            occupiers_total(claimant_or_partner)
            - occupiers_total(claimant_or_partner & couple) / 2
        )
        # 13D(3)(b): any other person who is not a child.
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
