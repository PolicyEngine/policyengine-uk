from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    lives_elsewhere,
)
from policyengine_uk.variables.household.income._householder_rent import (
    uc_commercial_payer,
)


def non_dependant_within_benefit_unit(person, period):
    """Whether someone would be a non-dependant in their own family's claim if
    they normally lived in the home."""
    # UC Regs 2013 Sch 4 para 9(1)(a)-(b) and (2)(a), (b), (c), (g); WRA 2012 s.40.
    not_a_child = ~person("is_child_for_universal_credit", period)
    claimant_or_partner = person("is_uc_assessed_claimant", period)
    qualifying_young_person = person(
        "is_qualifying_young_person_for_universal_credit", period
    )
    # Para 9(2)(c) and (3): the claimant's or partner's foster child.
    foster_child = person("is_lha_foster_child", period)
    return (
        not_a_child
        & ~claimant_or_partner
        & ~qualifying_young_person
        & ~uc_commercial_payer(person, period)
        & ~foster_child
    )


class is_benefit_unit_non_dependant_for_universal_credit(Variable):
    value_type = bool
    entity = Person
    label = "Non-dependant within the benefit unit for Universal Credit"
    documentation = (
        "A known noncommercial agreement does not exclude a payer. A commercial "
        "close-relative payer remains excluded here, while their own housing support "
        "is separately barred under Schedule 2 paragraph 5. "
        "A member of the benefit unit, aged 16 or over, who is neither the "
        "claimant or partner nor a qualifying young person. The benefit unit "
        "follows the survey's family, which can include an adult child or a "
        "16 to 19 year old who is not a qualifying young person. In Universal "
        "Credit law such a person is not in the claimant's family but is a "
        "non-dependant of the renter: they normally live in the accommodation "
        "and are none of the persons excluded by Sch 4 para 9(2). A qualifying "
        "young person the renter is responsible for is a member of the "
        "renter's extended benefit unit, and one no one is responsible for, "
        "for example one looked after by a local authority, is excluded by "
        "para 9(2)(g). A child, under 16, is always one or the other. A "
        "foster child of the claimant or partner, aged 16 or 17 "
        "(is_lha_foster_child), is not a non-dependant of their foster "
        "parent (para 9(2)(c) and (3)); another renter's claim can count "
        "them (uc_non_dependant_claim). A person liable for the household "
        "rent or "
        "for commercial payments to the householder is excluded under "
        "para 9(2)(d), whoever heads the household. Where the renter claims as a "
        "single person under reg 3(3) (uc_is_ineligible_partner), "
        "para 9(2)(b) excludes the other member of the couple. Someone who "
        "does not normally live in the accommodation is left out, such as a "
        "hospital patient of more than 52 weeks "
        "(is_hospital_patient_for_over_52_weeks): para 11(6) excludes a "
        "non-dependant whose absence exceeds 6 months."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/11",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/3",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/4",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/ukpga/2012/5/section/40",
    )

    def formula(person, period, parameters):
        # Paras 9(2) and 11(6): someone who has left the home is not one.
        return non_dependant_within_benefit_unit(person, period) & ~lives_elsewhere(
            person, period
        )
