from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
    outside_joint_occupiers,
)


def housing_benefit_has_resident_non_dependant(benunit, period, eligible=True):
    """Check residence for all non-dependants, or only the eligible people."""
    person = benunit.members
    in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
    outside = outside_joint_occupiers(benunit, period)
    other = person("is_non_dependant_of_household_head", period)
    source = where(outside, other, in_unit) & eligible
    residents = non_dependants_residing_with(benunit, period, source)
    joint_occupier = benunit.any(
        ~outside & person("is_liable_for_household_rent", period)
    )
    return where(joint_occupier, residents > 0, benunit.any(in_unit & eligible))


class housing_benefit_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a non-dependant residing with them (Housing Benefit)"
    documentation = (
        "Whether the claimant has a non-dependant under reg 3 who normally "
        "resides with them. An adult relative in a joint occupier's model "
        "benefit unit can be a non-dependant of either or both claimants, "
        "according to normal residence and the exclusions in reg 3. "
        "The input non_dependant_normally_resides_with identifies the "
        "joint occupiers that a non-dependant normally resides with. "
        "A boarder's or lodger's own claim counts their in-unit non-dependants."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://www.legislation.gov.uk/nisr/2006/405/regulation/14D",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=33",
    )

    def formula(benunit, period, parameters):
        return housing_benefit_has_resident_non_dependant(benunit, period)
