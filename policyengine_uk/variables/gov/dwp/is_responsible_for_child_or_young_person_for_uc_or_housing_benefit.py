from policyengine_uk.model_api import *


class is_responsible_for_child_or_young_person_for_uc_or_housing_benefit(Variable):
    """Responsible for a child or young person under UC or Housing Benefit rules.

    Universal Credit's LHA shared accommodation test
    (is_lha_shared_accommodation_rate_specified_renter) reads this. UC counts
    a child or qualifying young person (UC Regs 2013 regs 4-5); Housing
    Benefit counts a child or young person, whose young-person test follows
    Child Benefit (HB Regs 2006 regs 2, 19). A Housing Benefit young person
    who falls outside the UC qualifying young person definition counts as a
    non-dependant under Sch 4 para 9. lha_renter_has_non_dependant identifies
    them when uc_non_dependant_claim assigns them to a household-rent claim.
    Under para 9(2)(f), the legacy and age-16 proxies leave out people another
    claim counts. They still cover members with no assignment, such as
    those in a boarder's or lodger's own claim or in a family with no
    candidate claim.
    Housing Benefit's own test does not read this: housing_benefit_LHA_category
    reads is_housing_benefit_young_individual (is_single_person and age) and
    housing_benefit_has_non_dependant (HB reg 13D(2)(a)(i)). The benefit
    cap rates, where a non-dependant does not matter, read each scheme's own
    responsibility test.

    The UC test includes reg 5(1)(a), which makes a 16-year-old a qualifying
    young person until the 1 September after their 16th birthday, whatever
    their education. Housing Benefit's young person follows Child Benefit,
    whose school-leaver rules (Child Benefit (General) Regulations 2006 regs 4,
    5 and 7) fall outside the model, so a 16-year-old in the benefit unit
    who is neither claimant nor partner also counts here for the year
    unless another claim counts them.
    """

    value_type = bool
    entity = BenUnit
    label = "Responsible for a child or young person (UC or Housing Benefit)"
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/5",
        "https://www.legislation.gov.uk/uksi/2013/376/schedule/4/paragraph/9",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
    )

    def formula(benunit, period, parameters):
        person = benunit.members
        age = person("age", period)
        claim = person("uc_non_dependant_claim", period)
        own_position = benunit.project(np.arange(1, benunit.count + 1))
        # Sch 4 para 9(2)(f): leave out a person another claim counts.
        counted_elsewhere = (claim > 0) & (claim != own_position)
        sixteen = (
            (age >= 16)
            & (age < 17)
            & ~person("is_claimant_or_partner", period)
            & ~counted_elsewhere
        )
        legacy_person = person("is_child_or_young_person_for_legacy_benefits", period)
        legacy_before = benunit(
            "is_responsible_for_child_or_young_person_for_legacy_benefits", period
        )
        moved_legacy = benunit.any(legacy_person & counted_elsewhere)
        remaining_legacy = benunit.any(legacy_person & ~counted_elsewhere)
        legacy = legacy_before & (~moved_legacy | remaining_legacy)
        return (
            benunit(
                "is_responsible_for_child_or_qualifying_young_person_for_universal_credit",
                period,
            )
            | legacy
            | benunit.any(sixteen)
        )
