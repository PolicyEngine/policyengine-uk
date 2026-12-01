from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.joint_tenant_in_household_head_household import (
    in_joint_tenants_single_household,
)


class housing_benefit_shares_accommodation(Variable):
    value_type = bool
    entity = BenUnit
    label = "Lacks exclusive use of self-contained accommodation (Housing Benefit)"
    documentation = (
        "Whether the family lacks exclusive use of two or more rooms, or of "
        "one room with a bathroom, toilet and kitchen. Rooms shared only with "
        "the family's own household, its non-dependants or people who pay it "
        "rent still count as exclusive. A boarder or lodger shares the "
        "householder's rooms. The model presumes that liable families in "
        "separate households share facilities. Families in one household "
        "retain exclusive use when they share rooms only with each other. "
        "The household input "
        "is_shared_accommodation marks any other case. Set this variable "
        "directly where the family has exclusive use, for example of a "
        "bedroom and sitting room."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
    )

    def formula(benunit, period, parameters):
        # HB Regs 2006 reg 13D(2)(b): exclusive use of two or more rooms, or
        # of one room, a bathroom and toilet and a kitchen or facilities for
        # cooking, excluding rooms shared with anyone other than a member of
        # the household, a non-dependant or a person who pays rent.
        person = benunit.members
        household_input = benunit.any(
            person.household("is_shared_accommodation", period)
        )
        boarder_or_lodger = benunit.any(person("pays_rent_to_householder", period))
        # Count other tenant families identified by either rent liability input.
        sharer = (
            benunit("liable_for_share_of_household_rent", period)
            | benunit.any(person("is_liable_for_household_rent", period))
        ) & ~benunit("benunit_contains_household_head", period)
        in_sharer_family = benunit.project(sharer)
        rent_is_shared = benunit.any(person.household.any(in_sharer_family))
        # A joint tenant in the claimant's household is a member of it, so
        # the families of a single household share rooms with a joint
        # occupier outside it only: a family sharing the rent that is not in
        # the household head's household.
        single = in_joint_tenants_single_household(benunit, period)
        outside_single_household = in_sharer_family & ~benunit.project(single)
        shares_with_another_household = where(
            single,
            benunit.any(person.household.any(outside_single_household)),
            rent_is_shared,
        )
        liable = benunit("benunit_is_rent_liable", period)
        return (
            household_input
            | boarder_or_lodger
            | (shares_with_another_household & liable)
        )
