from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    child_bedrooms,
)
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
)
from policyengine_uk.variables.household.income._householder_rent import (
    hb_commercial_payer,
    householder_rent_facts_known,
    joint_tenant_outside_hb_family,
    separate_lodger_liability,
)


def housing_benefit_other_occupiers(benunit, period, other_occupier):
    """For each family, the sum of ``other_occupier`` (a count or weight for
    each occupier shared between claims, zero for anyone else) over the people who occupy its dwelling (HB Regs 2006
    reg 13D(12)), before the caller limits it to claims by families liable
    for the rent. A boarder or lodger excluded from non-dependants by the
    commercial payment rule occupies the dwelling of every such claim.
    Other occupiers count where they normally reside (LHA
    Guidance Manual paras 2.093 and 2.110; see
    non_dependant_normally_resides_with), by default every one."""
    person = benunit.members
    boarder_or_lodger = hb_commercial_payer(person, period)
    of_every_claim = benunit.max(
        person.household.sum(other_occupier * boarder_or_lodger)
    )
    non_dependants = non_dependants_residing_with(
        benunit, period, other_occupier * ~boarder_or_lodger
    )
    return of_every_claim + non_dependants


def occupies_dwelling_in_own_claim(person, period):
    """Whether the size criteria of the person's own family's claim count them
    as living in the home. Someone who no longer lives there (lives_elsewhere)
    has no bedroom, unless they are the claimant, the partner or a child or
    young person, whose own rules on absence (HB Regs 2006 reg 7(16)-(17))
    are not modelled."""
    own_family = person("is_claimant_or_partner", period) | person(
        "is_child_or_qualifying_young_person_for_child_benefit", period
    )
    return own_family | ~lives_elsewhere(person, period)


def housing_benefit_occupiers_total(benunit, period):
    """A function that totals a person-level quantity over the occupiers in
    the claim's Housing Benefit size criteria (HB Regs 2006 reg 13D(3), with
    "occupiers" as defined in 13D(12)): the family's own members and, for a
    family liable for the household's rent (the household head's or a
    sharer's), the members of the household's families not liable for it
    (non-dependants and people paying the householder), with their
    children. Where the rent is shared, a non-dependant and their children
    count for each joint occupier they normally reside with, by default every
    one (see housing_benefit_other_occupiers)."""
    person = benunit.members
    liable_family = person.benunit.any(person("is_liable_for_household_rent", period))
    # Reg 13D(12) excludes the other joint tenant, not an adult lodger
    # recorded in that tenant's unit. Count the lodger among the shared
    # occupiers instead of counting them a second time in their own unit.
    lodger = (
        liable_family
        & separate_lodger_liability(person, period)
        & hb_commercial_payer(person, period)
    )
    other = ~liable_family | lodger
    is_liable_claim = benunit.any(person("is_liable_for_household_rent", period))
    # HB Regs 2006 reg 21(3): a child or young person placed with the
    # claimant or partner as a foster child or for adoption does not occupy
    # the claimant's dwelling. Every limb names a placement "with the
    # claimant or his partner", so a child placed with a non-dependant,
    # boarder or lodger is one of the persons who occupy the claimant's
    # dwelling as their home (13D(12)) and counts in the claimant's size
    # criteria, while the carer's own claim leaves them out.
    placed = person("is_child_or_young_person_placed_with_family", period)

    # A non-dependant shared by joint tenants counts in each one's size
    # criteria (LHA Guidance Manual para 2.110); one who lives with one joint
    # tenant only counts for that tenant alone (para 2.093, example 2). See
    # housing_benefit_other_occupiers.
    joint_tenant = joint_tenant_outside_hb_family(person, period)

    # Reg 13D(12) counts those who occupy the dwelling as their home. A
    # patient does so for up to 52 weeks of absence (reg 7(17)). After that
    # another family's claim leaves them out, whoever they are.
    own_occupier = (
        occupies_dwelling_in_own_claim(person, period)
        & ~placed
        & ~lodger
        & ~joint_tenant
    )
    other_occupier = other & ~lives_elsewhere(person, period)

    def occupiers_total(values, in_other_claims=None):
        """Total ``values`` over the occupiers. ``in_other_claims`` gives the
        values for other families' claims where they differ."""
        if in_other_claims is None:
            in_other_claims = values
        own = benunit.sum(values * own_occupier)
        others = housing_benefit_other_occupiers(
            benunit, period, in_other_claims * other_occupier
        )
        return own + where(is_liable_claim, others, 0)

    return occupiers_total


def housing_benefit_couple_weights(person, period):
    """Count one couple only in claims that include both partners."""
    partner = person("is_claimant_or_partner", period)
    couple = (person.benunit.sum(partner) == 2) & person.benunit("is_couple", period)
    # A commercial lodger counts in every joint tenant's claim. When the
    # other partner counts only where they normally reside, that partner
    # alone identifies the claims in which the pair can share a room.
    commercial = hb_commercial_payer(person, period)
    mixed = householder_rent_facts_known(person, period) & (
        person.benunit.sum(partner & commercial) == 1
    )
    return (partner & couple) * where(mixed, ~commercial, 0.5)


def housing_benefit_couples(benunit, period, counted=True):
    """The couples among the claim's occupiers, or those ``counted`` marks. A
    couple is one in its own claim. In another family's claim it is one only
    while both partners live in the home (lives_elsewhere)."""
    person = benunit.members
    occupiers_total = housing_benefit_occupiers_total(benunit, period)
    weights = housing_benefit_couple_weights(person, period) * counted
    partner_away = person.benunit.any(
        person("is_claimant_or_partner", period) & lives_elsewhere(person, period)
    )
    return occupiers_total(weights, in_other_claims=weights * ~partner_away)


def housing_benefit_child_bedrooms(benunit, period, cannot_share=None):
    """The bedrooms for the occupiers' children under 16 in the Housing
    Benefit size criteria (HB Regs 2006 reg 13D(3)(c)-(e)): the claimant's own
    and other families', pairing children across all the occupiers.
    ``cannot_share`` marks children who cannot share a bedroom; each counted
    child so marked has a room of their own (13D(3)(ba)) and the others are
    paired as usual."""
    person = benunit.members
    occupiers_total = housing_benefit_occupiers_total(benunit, period)
    age = person("age", period)
    under_16 = age < 16
    male = person("is_male", period)
    under_10 = age < 10
    if cannot_share is None:
        cannot_share = np.zeros_like(under_16)
    sharing = ~cannot_share
    return occupiers_total(cannot_share & under_16) + child_bedrooms(
        occupiers_total(sharing & under_10 & male),
        occupiers_total(sharing & ~under_10 & under_16 & male),
        occupiers_total(sharing & under_10 & ~male),
        occupiers_total(sharing & ~under_10 & under_16 & ~male),
    )


def housing_benefit_bedrooms_if_able_to_share(benunit, period):
    """The bedrooms in the Housing Benefit size criteria if every occupier
    could share: housing_benefit_LHA_allowed_bedrooms without the bedrooms
    for children and couples who cannot share a bedroom
    (housing_benefit_LHA_cannot_share_bedrooms), but with the additional
    bedrooms of 13D(3A) and (3B)."""
    # HB Regs 2006 reg 13D(3) with "occupiers" as defined in 13D(12).
    person = benunit.members
    age = person("age", period)
    claimant_or_partner = person("is_claimant_or_partner", period)
    occupiers_total = housing_benefit_occupiers_total(benunit, period)
    # 13D(3)(zb), (a): one bedroom for each couple or single claimant.
    couples = housing_benefit_couples(benunit, period)
    adult_units = occupiers_total(claimant_or_partner) - couples
    # 13D(3)(b): any other person who is not a child.
    other_adults = occupiers_total((age >= 16) & ~claimant_or_partner)
    # 13D(3)(c)-(e): the occupiers' children, the claimant's own and other
    # families', share rooms with each other.
    rooms_for_children = housing_benefit_child_bedrooms(benunit, period)
    # 13D(3A) and (3B): additional bedrooms.
    additional = benunit("housing_benefit_LHA_additional_bedrooms", period)
    return max_(adult_units, 1) + other_adults + rooms_for_children + additional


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
        "outside the claimant's household and a non-dependant, boarder or "
        "lodger who no longer lives there, such as a hospital patient of more "
        "than 52 weeks (is_hospital_patient_for_over_52_weeks). For the "
        "household head's family or a sharer's, that is its own family, the "
        "household's "
        "non-dependants and anyone paying the householder rent, with their "
        "children. A separate commercial lodger in a joint tenant's unit "
        "counts for each tenant. Where "
        "the rent is shared, a non-dependant and their children count for "
        "each joint occupier they normally reside with, by default every one "
        "(see non_dependant_normally_resides_with). A "
        "boarder's or lodger's own claim counts only their own family. A "
        "child or young person placed with the claimant or partner as a "
        "foster child or for adoption does not occupy the claimant's "
        "dwelling, so the claimant's own claim leaves them out; a child "
        "placed with a non-dependant, boarder or lodger occupies the "
        "claimant's dwelling and counts in the claimant's size criteria. "
        "Children and couples who cannot share a bedroom because of "
        "disability have bedrooms of their own, so far as the dwelling has "
        "them (see housing_benefit_LHA_cannot_share_bedrooms)."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/2",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/7",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/21",
    )

    def formula(benunit, period, parameters):
        able_to_share = housing_benefit_bedrooms_if_able_to_share(benunit, period)
        # 13D(3)(za), (zb) and (ba): children and couples who cannot share a
        # bedroom because of disability.
        cannot_share = benunit("housing_benefit_LHA_cannot_share_bedrooms", period)
        return able_to_share + cannot_share
