from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.LHA_allowed_bedrooms import (
    other_family_non_dependants,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    assigned_from_renter_family,
    sum_by_uc_non_dependant_claim,
    uc_non_dependant_child_claim,
)


class lha_renter_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "LHA renter has a non-dependant (Universal Credit)"
    documentation = (
        "A renter with a non-dependant under Universal Credit Regulations "
        "2013 Sch 4 para 9 fails the third condition in para 28(4), so para "
        "27's shared accommodation rate does not apply. The flag follows "
        "the size criteria: it counts assigned adults and their children, "
        "any of the remaining "
        "non-dependants whom the default claim pools and non-dependants in "
        "a boarder's or lodger's own claim. Housing Benefit uses "
        "housing_benefit_has_non_dependant."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        claimant_or_partner = person("is_claimant_or_partner", period)
        age = person("age", period)
        # Apply the legacy young-person test and age-16 proxy only to
        # members the assignment leaves on the in-unit route.
        child_or_qyp = (
            person("is_child_or_qualifying_young_person_for_universal_credit", period)
            | person("is_child_or_young_person_for_legacy_benefits", period)
            | person("is_child_or_young_person_placed_with_family", period)
            | ((age >= 16) & (age < 17))
        )
        claim = person("uc_non_dependant_claim", period)
        dep_claim = uc_non_dependant_child_claim(person, period, claim)
        routed = assigned_from_renter_family(person, period, claim)
        # Para 9(2)(c): the foster child never counts as the foster parent's
        # non-dependant, even when no other claim can count them.
        foster_child = person("is_lha_foster_child", period)
        within_benefit_unit = benunit.any(
            ~claimant_or_partner & ~child_or_qyp & ~routed & ~foster_child
        )
        assigned = sum_by_uc_non_dependant_claim(benunit, claim + dep_claim)
        # UC Regs 2013 Sch 4 para 28(4): "no person is a non-dependant in
        # relation to the renter". The people from other families whom the
        # counting claim treats as its non-dependants are those whose
        # bedrooms LHA_allowed_bedrooms counts in that claim (para 9(1)(c)
        # and 9(2)), so the flag reads the same helper.
        counted = benunit("uc_non_dependants_counted", period)
        non_dependant = other_family_non_dependants(benunit, period, claim, dep_claim)
        other_family = counted * benunit.max(person.household.sum(non_dependant))
        return within_benefit_unit | ((other_family + assigned) > 0)
