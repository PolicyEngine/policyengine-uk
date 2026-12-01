from policyengine_uk.model_api import *


def uc_non_dependant_claim_candidates(benunit, period):
    liable_family = benunit.any(benunit.members("is_liable_for_household_rent", period))
    return (
        liable_family
        & benunit("is_uc_eligible", period)
        & benunit("claims_universal_credit", period)
        & benunit("would_claim_uc_housing_costs_element", period)
        & ~benunit("in_specified_or_temporary_accommodation", period)
    )


class uc_non_dependants_counted(Variable):
    value_type = bool
    entity = BenUnit
    label = "Default Universal Credit claim for the household's non-dependants"
    documentation = (
        "Whether this family comes first among the families liable for the "
        "household's rent that qualify for and claim Universal Credit "
        "with a housing costs element. "
        "The household head's family takes priority, then the first sharer "
        "in input order. This sets the default for uc_non_dependant_claim "
        "and selects the claim that counts any remaining non-dependants."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"

    def formula(benunit, period, parameters):
        # UC Regs 2013 Sch 4 para 9(2)(e)-(f).
        person = benunit.members
        claims = uc_non_dependant_claim_candidates(benunit, period)
        head_family = benunit("benunit_contains_household_head", period)
        # Order the claims: the household head's family first, then the
        # others in the order the families were given.
        position = np.arange(len(head_family))
        order = where(head_family, -1, position)
        key = where(claims, order, np.inf)
        first = benunit.max(person.household.min(benunit.project(key)))
        return claims & (key == first)
