from policyengine_uk.model_api import *


class uc_non_dependants_counted(Variable):
    value_type = bool
    entity = BenUnit
    label = "Universal Credit claim that counts pooled non-dependants"
    documentation = (
        "Whether the model selects this benefit unit to count the pooled "
        "non-dependants. It considers units with a member liable for the "
        "household’s qualifying rent that are eligible for and claim Universal "
        "Credit. "
        "The model chooses the household head’s unit if it qualifies. "
        "Otherwise it chooses the first qualifying unit in input order. The "
        "flag can be true with an empty pool. Under Schedule 4, the membership "
        "rule excludes a person already treated as a non-dependant by another "
        "claimant liable for payments for the same accommodation."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/nisr/2016/216/schedule/4/paragraph/8",
    )

    def formula(benunit, period, parameters):
        # UC Regs 2013 Sch 4 para 9(2)(e)-(f).
        person = benunit.members
        liable_family = benunit.any(
            person("uc_liable_for_qualifying_household_rent", period)
        )
        claims = (
            liable_family
            & benunit("is_uc_eligible", period)
            & benunit("claims_universal_credit", period)
        )
        head_family = benunit("benunit_contains_household_head", period)
        # Order the claims: the household head's family first, then the
        # others in the order the families were given.
        position = np.arange(len(head_family))
        order = where(head_family, -1, position)
        key = where(claims, order, np.inf)
        first = benunit.max(person.household.min(benunit.project(key)))
        return claims & (key == first)
