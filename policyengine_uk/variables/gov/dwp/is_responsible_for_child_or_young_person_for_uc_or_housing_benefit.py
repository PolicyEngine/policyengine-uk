from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction.uc_non_dependant_claim import (
    claim_target,
)


class is_responsible_for_child_or_young_person_for_uc_or_housing_benefit(Variable):
    """Responsible for a child or young person under UC or Housing Benefit rules.

    Universal Credit's LHA shared accommodation test
    (is_lha_shared_accommodation_rate_specified_renter) reads this. UC counts
    a child or qualifying young person (UC Regs 2013 regs 4-5); Housing
    Benefit counts a child or young person, whose young-person test follows
    Child Benefit (HB Regs 2006 regs 2, 19). A Housing Benefit young person
    who is not a UC qualifying young person is, under UC, a non-dependant
    (UC Sch 4 para 9), which the household composition proxy
    (lha_renter_has_non_dependant) does not identify. Either way the renter
    is not limited to the shared accommodation rate (UC Sch 4 para
    28(3)-(4)), so the UC test reads responsibility under either scheme.
    Housing Benefit's own test does not read this: housing_benefit_LHA_category
    reads is_housing_benefit_young_individual (is_single_person and age) and
    housing_benefit_has_non_dependant (HB reg 13D(2)(a)(i)). The benefit
    cap rates, where a non-dependant does not matter, read each scheme's own
    responsibility test.

    The UC test includes reg 5(1)(a), which makes a 16-year-old a qualifying
    young person until the 1 September after their 16th birthday, whatever
    their education. Housing Benefit's young person follows Child Benefit,
    whose school-leaver rules (Child Benefit (General) Regulations 2006 regs 4,
    5 and 7) are not modelled, so a 16-year-old in the benefit unit who is not
    a claimant or partner also counts here for the year. A child or young
    person who follows a parent to another renter's claim under Sch 4
    para 9(2)(g) no longer counts for the original renter.
    """

    value_type = bool
    entity = BenUnit
    label = "Responsible for a child or young person (UC or Housing Benefit)"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/28",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        age = person("age", period)
        sixteen = (age >= 16) & (age < 17) & ~person("is_claimant_or_partner", period)
        responsible = (
            benunit(
                "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
                period,
            )
            | benunit(
                "is_responsible_for_child_or_young_person_for_legacy_benefits", period
            )
            | benunit.any(sixteen)
        )
        # Paras 9(2)(g) and 28(3). A child or young person who follows
        # their parent to another claim no longer exempts this renter.
        target = claim_target(benunit, period)
        moved = (target >= 0) & (target != benunit.members_entity_id)
        renter = benunit.any(person("is_liable_for_household_rent", period))
        young = (
            sixteen
            | person("is_child_or_qualifying_young_person_for_universal_credit", period)
            | person("is_child_or_young_person_for_legacy_benefits", period)
        )
        return responsible & (
            ~renter | ~benunit.any(young & moved) | benunit.any(young & ~moved)
        )
