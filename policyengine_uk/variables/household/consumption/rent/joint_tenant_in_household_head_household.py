from policyengine_uk.model_api import *


class joint_tenant_in_household_head_household(Variable):
    value_type = bool
    entity = BenUnit
    label = "Joint tenant in the household head's household"
    documentation = (
        "Whether this family, which shares liability for the household's rent "
        "with the resolved household head's family (see "
        "liable_for_share_of_household_rent), forms a single household with "
        "that family. An adult son who shares a common household and tenancy "
        "with his mother is one example. Housing Benefit counts joint tenants "
        "in the claimant's household as occupiers in the size criteria. "
        "Set this input on a family sharing liability with the head's family. "
        "The default is a separate household."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/13D",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=26",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=34",
    )


def in_joint_tenants_single_household(benunit, period):
    """Mark the resolved head's family and the rent sharers who join it."""
    person = benunit.members
    head_family = benunit("benunit_contains_household_head", period)
    joining_family = (
        benunit("joint_tenant_in_household_head_household", period)
        & benunit("liable_for_share_of_household_rent", period)
        & ~head_family
    )
    someone_joins = benunit.any(person.household.any(benunit.project(joining_family)))
    return joining_family | (head_family & someone_joins)
