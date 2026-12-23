from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    outside_joint_occupiers,
    rent_shared_with_another_family,
)
from policyengine_uk.variables.household.demographic.has_non_dependant_for_severe_disability_premium import (
    severe_disability_non_dependant,
)
from policyengine_uk.variables.household.income._householder_rent import (
    close_relative_of_householder,
    ctr_commercial_payer,
)


def has_esa_non_dependant(family, period, parameters, couple):
    """Residents who prevent the premium under ESA regulation 71."""
    person = family.members
    # Reg 71(2)(b) excludes young people outside the claimant's family.
    young = person("is_qualifying_young_person_for_child_benefit", period)

    def blocks(excluded):
        return severe_disability_non_dependant(
            family, period, parameters, excluded=young | excluded
        )

    # Reg 71(1) and (6). Where families share the rent, a resident can
    # live with just one of them. The joint occupier assertion covers
    # the liability and history conditions in paragraphs (4) to (6).
    residence = family("non_dependant_normally_resides_with", period)
    values = residence.possible_values
    other_family = outside_joint_occupiers(family, period)
    head_only = other_family & family.project(residence == values.HOUSEHOLD_HEAD_FAMILY)
    sharers_only = (
        other_family
        & family.project(rent_shared_with_another_family(family, period))
        & family.project(residence == values.OTHER_JOINT_OCCUPIERS)
    )

    # Reg 71(3)(a)-(c). The benefit unit represents the payer's or
    # landlord's household. Rent paid to the head only excludes the payer
    # for that couple. A third family in the dwelling still counts.
    payer = ctr_commercial_payer(person, period)
    if not (payer | head_only | sharers_only).any():
        return blocks(False)
    head = person("is_resolved_household_head", period)
    head_family = family("benunit_contains_household_head", period)
    head_unit = family.project(head_family)
    lodgers = payer | (
        ~head_unit
        & person.benunit.any(payer)
        & ~close_relative_of_householder(person, period)
    )
    receives = person.household.any(couple & head)
    pays = family.any(couple & payer)
    sharer = family("liable_for_share_of_household_rent", period) & ~head_family
    # A joint tenant can also owe the head for a room. Remove everyone
    # excluded for that family before testing whether anyone remains.
    blocked = blocks(False)
    for applies, excluded in (
        (head_family, sharers_only | (receives & lodgers)),
        (pays & ~sharer, head_unit),
        (sharer & ~pays, head_only),
        (sharer & pays, head_unit | head_only),
    ):
        if applies.any() and excluded.any():
            blocked = where(applies, blocks(excluded), blocked)
    return blocked


class esa_income_severe_disability_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Resident who prevents the ESA severe disability premium"
    documentation = (
        "Whether someone living with the claimant or partner prevents the "
        "severe disability premium in income-related ESA under ESA "
        "Regulations 2008 regulation 71 and Schedule 4 paragraph 6. It leaves "
        "out a young person outside the claimant's family, a commercial payer "
        "or landlord who isn't a close relative, and a resident who lives "
        "only with another family that shares the rent. The mixed-age limit "
        "(esa_income_mixed_age_limit) reads it with no income-related ESA in "
        "the family."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2008/794/regulation/71",
        "https://www.legislation.gov.uk/uksi/2008/794/schedule/4/paragraph/6",
    )

    def formula(benunit, period, parameters):
        couple = benunit.members("is_claimant_or_partner", period)
        return has_esa_non_dependant(benunit, period, parameters, couple)
