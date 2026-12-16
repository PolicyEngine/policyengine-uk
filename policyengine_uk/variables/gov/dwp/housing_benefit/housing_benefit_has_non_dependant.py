from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
)
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_head_only,
)


def housing_benefit_non_dependants(person, period):
    """The people who can be a joint tenant's non-dependants, and the
    commercial payers who are only the other tenants' (HB reg 3(2)(e)(i))."""
    tenant_family = person.benunit.any(person("is_liable_for_household_rent", period))
    shares_rent = person.benunit("share_of_household_rent", period) > 0
    commercial = commercial_payer_to_head_only(person, period, housing_benefit=True)
    # Reg 3(2)(a). An adult son outside a tenant's family can live with every
    # joint tenant. A payment cannot make a tenant's own partner or young
    # person a non-dependant. A family with a separate bill keeps its own.
    in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
    outside = person("is_non_dependant_of_household_head", period) & ~shares_rent
    eligible = where(
        tenant_family, in_unit, outside | commercial | (in_unit & shares_rent)
    )
    return eligible & ~commercial, eligible & commercial


def has_resident_non_dependant(benunit, period, include=True):
    """Whether a non-dependant marked by ``include`` lives with the claimant,
    for the shared accommodation rate and the severe disability premium."""
    person = benunit.members
    liable = benunit.any(person("is_liable_for_household_rent", period))
    shared, commercial = housing_benefit_non_dependants(person, period)
    residents = non_dependants_residing_with(benunit, period, shared & include)
    other_tenant = ~benunit("benunit_contains_household_head", period)
    paying = benunit.any(person.household.any(commercial & include))
    # A lodger, boarder or family with a separate bill counts only its own.
    own = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
    return where(
        liable, (residents > 0) | (other_tenant & paying), benunit.any(own & include)
    )


class housing_benefit_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a non-dependant residing with them (Housing Benefit)"
    documentation = (
        "Whether a non-dependant normally lives with the claimant. The "
        "claimant's family, including young people under reg 19 and children "
        "placed with it, can't be one (HB reg 3(2)(a) and (c)). An adult "
        "relative recorded in one joint tenant's benefit unit can be, for "
        "every tenant they normally live with: by default all of them, or "
        "those non_dependant_normally_resides_with names (reg 3(1) and (4)). "
        "Each of those tenants also counts them as an occupier under reg "
        "13D(12). A lodger, a boarder or a family with a tenancy of its own "
        "counts only the non-dependants in its own benefit unit."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=33",
    )

    def formula(benunit, period, parameters):
        return has_resident_non_dependant(benunit, period)
