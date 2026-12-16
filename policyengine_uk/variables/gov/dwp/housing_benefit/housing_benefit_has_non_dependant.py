from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
)
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_head_only,
)


def housing_benefit_non_dependants(person, period):
    """People who can count by residence, and payers who count only for
    other tenants under HB reg 3(2)(e)(i)."""
    # Reg 3(2)(a). An adult son outside the statutory family can live
    # with every joint tenant, even in a tenant's survey benefit unit.
    in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
    other = person("is_non_dependant_of_household_head", period) & (
        person.benunit("share_of_household_rent", period) <= 0
    )
    commercial = commercial_payer_to_head_only(person, period, housing_benefit=True)
    # The payment cannot make a tenant's own young person or partner
    # their non-dependant (reg 3(2)(a)).
    tenant_family = person.benunit.any(person("is_liable_for_household_rent", period))
    eligible = in_unit | (~tenant_family & (other | commercial))
    return eligible & ~commercial, eligible & commercial


def has_resident_non_dependant(benunit, period, include=True):
    """Apply the same residence test to the shared rate and the HB premium."""
    person = benunit.members
    liable = benunit.any(person("is_liable_for_household_rent", period))
    shared, commercial = housing_benefit_non_dependants(person, period)
    residents = non_dependants_residing_with(benunit, period, shared & include)
    other_tenant = ~benunit("benunit_contains_household_head", period)
    payer = other_tenant & benunit.any(person.household.any(commercial & include))
    # A boarder's or lodger's own claim counts only its own non-dependants.
    own = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
    return where(liable, (residents > 0) | payer, benunit.any(own & include))


class housing_benefit_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a non-dependant residing with them (Housing Benefit)"
    documentation = (
        "Under HB regs 3(1), (2)(a) and (4), a non-dependant in a joint "
        "tenant's benefit unit counts for each tenant they normally live "
        "with, by default all of them. They also occupy each such tenant's "
        "dwelling under reg 13D(12). The family, including young people "
        "under reg 19, and children placed with it are excluded."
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
