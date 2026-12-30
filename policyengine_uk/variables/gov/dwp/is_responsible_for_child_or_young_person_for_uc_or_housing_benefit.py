from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.gov.dwp.universal_credit.housing_costs_element.non_dep_deduction._uc_claims import (
    counts_in_own_family,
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
    with its school-leaver rules (Child Benefit (General) Regulations 2006 regs
    4, 5 and 7: is_qualifying_young_person_for_child_benefit). A 16-year-old in
    the benefit unit who is not a claimant or partner also counts here for the
    year. A renting family
    that claims Universal Credit is not responsible for a child or young
    person who follows a parent to another claim, or whose parent no claim
    counts (UC Sch 4 para 9(2)(g)). Nor does a Housing Benefit young person
    or a 16-year-old who has left the home, such as a hospital patient of
    more than 52 weeks, count here unless they are also a child or
    qualifying young person for UC.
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
        # UC reg 5(5). A claimant is not anyone's qualifying young person.
        # A young person under Housing Benefit rules only is a non-dependant for
        # Universal Credit, so they count while they live in the home (Sch 4
        # paras 9(2) and 11(6)).
        only_for_housing_benefit = (
            sixteen | person("is_child_or_young_person_for_legacy_benefits", period)
        ) & ~lives_elsewhere(person, period)
        young = (
            only_for_housing_benefit
            | person("is_child_or_qualifying_young_person_for_universal_credit", period)
        ) & ~person("is_uc_claimant", period)
        # Paras 9(2)(g) and 28(3). A child or young person exempts only a
        # renter whose own claim counts them.
        return benunit.any(young & counts_in_own_family(benunit, period))
