from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)


class is_responsible_for_child_or_young_person_for_uc_or_housing_benefit(Variable):
    """Responsible for a child or young person under UC or Housing Benefit rules.

    Universal Credit's LHA shared accommodation test
    (is_lha_shared_accommodation_rate_specified_renter) reads this. UC counts
    a child or qualifying young person (UC Regs 2013 regs 4-5); Housing
    Benefit counts a child or young person, whose young-person test follows
    Child Benefit (HB Regs 2006 regs 2, 19). A Housing Benefit young person
    who is not a UC qualifying young person is, under UC, a non-dependant
    (UC Sch 4 para 9). The ordinary household composition test in
    lha_renter_has_non_dependant omits that young person. When a patient
    leaves, someone_stays_when_a_patient_leaves checks whether the young
    person remains at home as a UC non-dependant. Either responsibility
    or a resident non-dependant rules out the shared accommodation rate
    (UC Sch 4 para 28(3)-(4)), so the UC test reads responsibility under
    either scheme. That holds only while the young person lives at home.
    If all the family's children or young people have left the home
    (lives_elsewhere), for example because they have been away
    in hospital for more than 52 weeks, responsibility under Housing
    Benefit rules does not count here: under UC they are neither the renter's
    responsibility nor a non-dependant.
    Housing Benefit's own test does not read this: housing_benefit_LHA_category
    reads is_housing_benefit_young_individual (is_single_person and age) and
    housing_benefit_has_non_dependant (HB reg 13D(2)(a)(i)). The benefit
    cap rates, where a non-dependant does not matter, read each scheme's own
    responsibility test.

    The UC test includes reg 5(1)(a), which makes a 16-year-old a qualifying
    young person until the 1 September after their 16th birthday, whatever
    their education. Housing Benefit's young person follows Child Benefit,
    including its rules for school leavers (Child Benefit (General) Regulations
    2006 regs 4, 5 and 7; is_qualifying_young_person_for_child_benefit). So
    someone of 18 who has just left school can count for Housing Benefit and
    not for UC. Apart from those tests, a 16-year-old in the benefit unit who
    is not a claimant or partner counts here for the whole year, whatever the
    dates, unless they no longer live in the home and are not a UC qualifying
    young person.
    """

    value_type = bool
    entity = BenUnit
    label = "Responsible for a child or young person (UC or Housing Benefit)"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        age = person("age", period)
        sixteen = (age >= 16) & (age < 17) & ~person("is_claimant_or_partner", period)
        # UC Regs 2013 Sch 4 paras 9(2) and 11(6): a non-dependant normally
        # lives in the home. UC's own children and young people count below,
        # whether or not they are away.
        away = lives_elsewhere(person, period)
        young_person = person("is_child_or_young_person_for_legacy_benefits", period)
        only_young_people_away = benunit.any(young_person & away) & ~benunit.any(
            young_person & ~away
        )
        return (
            benunit(
                "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
                period,
            )
            | (
                benunit(
                    "is_responsible_for_child_or_young_person_for_legacy_benefits",
                    period,
                )
                & ~only_young_people_away
            )
            | benunit.any(sixteen & ~away)
        )
