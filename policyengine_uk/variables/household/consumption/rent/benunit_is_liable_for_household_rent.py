from policyengine_uk.model_api import *
from policyengine_uk.variables.household.income._householder_rent import (
    householder_rent_facts_known,
    is_joint_tenant,
)


class benunit_is_liable_for_household_rent(Variable):
    value_type = bool
    entity = BenUnit
    label = "Liable for the household's rent"
    documentation = (
        "Whether this family is liable for rent (benunit_is_rent_liable) "
        "other than as boarders or lodgers paying the householder. "
        "benunit_rent includes what members pay the householder, so a family "
        "whose only liability is that payment reads as rent-liable there; "
        "here it does not, and each member's own liability is "
        "pays_rent_to_householder. A separate joint tenancy remains liable "
        "when a member also has a known agreement with the householder. "
        "The non-dependant rules read this flag: "
        "a member of a liable family is not a non-dependant, while in a "
        "boarder's or lodger's family only those liable to pay the "
        "householder leave the count."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        payer = person("pays_rent_to_householder", period)
        # A known payment to the head cannot cancel a joint tenancy
        # (UC Sch 4 para 9(2)(d)). Keep the existing rule for unknowns.
        separate_tenancy = is_joint_tenant(benunit, period) & benunit.any(
            payer & householder_rent_facts_known(person, period)
        )
        return (
            benunit("benunit_is_rent_liable", period) & ~benunit.any(payer)
        ) | separate_tenancy
