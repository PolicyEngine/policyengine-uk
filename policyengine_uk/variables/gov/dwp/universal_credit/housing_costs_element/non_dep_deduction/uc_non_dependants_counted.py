from policyengine_uk.model_api import *


def uc_non_dependant_claim_candidates(benunit, period):
    liable_family = benunit.any(benunit.members("is_liable_for_household_rent", period))
    return (
        liable_family
        & benunit("benunit_is_renting", period)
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
        "Whether this family comes first among eligible Universal Credit "
        "claims with a rental tenure, a household-rent liability flag and "
        "would_claim_uc_housing_costs_element set, outside specified or "
        "temporary accommodation. These inputs apply even when the "
        "calculated housing costs element is zero. "
        "The model gives priority to the household head's family, then the "
        "first sharer in input order. This sets the default for "
        "uc_non_dependant_claim and selects the claim that counts any "
        "remaining non-dependants."
    )
    definition_period = YEAR
    reference = "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9"

    def formula(benunit, period, parameters):
        person = benunit.members
        claims = uc_non_dependant_claim_candidates(benunit, period)
        head_family = benunit("benunit_contains_household_head", period)
        # The model's default order starts with the household head's family,
        # followed by the other families in input order.
        position = np.arange(len(head_family))
        order = where(head_family, -1, position)
        key = where(claims, order, np.inf)
        first = benunit.max(person.household.min(benunit.project(key)))
        return claims & (key == first)
