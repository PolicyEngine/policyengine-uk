from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent._site_payment import (
    liable_for_rent_or_site,
)
from policyengine_uk.variables.household.income._householder_rent import (
    claim_share_of_direct_rent,
    joint_tenant_outside_hb_family,
)


class housing_benefit_shares_accommodation(Variable):
    value_type = bool
    entity = BenUnit
    label = "Lacks exclusive use of self-contained accommodation (Housing Benefit)"
    documentation = (
        "Whether the family lacks exclusive use of two or more rooms, or of "
        "one room with a bathroom, toilet and kitchen. Rooms shared only with "
        "the family's own household, its non-dependants or people who pay it "
        "rent still count as exclusive. The data record no rooms, so the "
        "model presumes that a boarder or lodger, and every family liable for "
        "a household's shared rent, lacks exclusive use, and the household "
        "input is_shared_accommodation marks any other case. The presumption "
        "is rebuttable: set this variable directly for a family with, for "
        "example, an exclusive bedroom and sitting room."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D"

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
        liable = liable_for_rent_or_site(person, period)
        other_families = benunit.max(person.household.sum(liable)) > benunit.sum(liable)
        # A separate bill does not itself imply shared accommodation.
        # Keep the survey presumption if the household already shares rent.
        flagged = benunit.any(
            person.household.any(
                person.benunit("liable_for_share_of_household_rent", period)
            )
        )
        tenant = benunit.any(liable & person("is_claimant_or_partner", period))
        shared = where(
            benunit.any(liable),
            tenant
            & (
                other_families
                | benunit.any(joint_tenant_outside_hb_family(person, period))
            ),
            flagged & (claim_share_of_direct_rent(benunit, period) > 0),
        )
        return household_input | boarder_or_lodger | shared
