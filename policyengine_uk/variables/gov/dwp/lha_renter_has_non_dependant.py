from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction._uc_claims import (
    sum_by_claim,
)
from policyengine_uk.variables.household.income._householder_rent import (
    uc_commercial_payer,
)


class lha_renter_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "LHA renter has a non-dependant (Universal Credit)"
    documentation = (
        "Universal Credit: whether this family's claim counts a non-dependant "
        "(uc_non_dependant_claim). A family that doesn't claim Universal "
        "Credit reads its own members too. A renter with a non-dependant "
        "fails the third condition in UC Regs 2013 Sch 4 para 28(4), so para "
        "27's shared accommodation rate does not apply to them. Joint "
        "tenants and other "
        "sharers of the rent, boarders and lodgers are not non-dependants, and "
        "the flag leaves out a child or qualifying young person no one in the "
        "renter's extended benefit unit is responsible for (para 9(2)(g)). A "
        "child or young person placed with the family as a foster child or "
        "for adoption is not the renter's non-dependant. Nor is a hospital "
        "patient of more than 52 weeks (is_hospital_patient_for_over_52_weeks). "
        "Housing Benefit uses "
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
        claimant_or_partner = person("is_uc_assessed_claimant", period)
        # A child or young person under either scheme (UC reg 5; HB reg 19)
        # is a dependant, not a non-dependant.
        age = person("age", period)
        # A foster child or a child placed for adoption is not a
        # non-dependant either (UC Sch 4 para 9(2)(c) and (g); HB reg 3(2)(c)
        # and reg 21(3)).
        child_or_qyp = (
            person("is_child_or_qualifying_young_person_for_universal_credit", period)
            | person("is_child_or_young_person_for_legacy_benefits", period)
            | person("is_child_or_young_person_placed_with_family", period)
            | ((age >= 16) & (age < 17))
        )
        within = (
            ~claimant_or_partner
            & ~child_or_qyp
            & ~uc_commercial_payer(person, period)
            & ~lives_elsewhere(person, period)
        )
        # Para 28(4). Include transfers in, and omit transfers out.
        return sum_by_claim(benunit, period, np.ones_like(within), within) > 0
