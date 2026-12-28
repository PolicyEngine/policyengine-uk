from policyengine_uk.model_api import *
from policyengine_uk.variables.household.consumption.rent.non_dependant_normally_resides_with import (
    non_dependants_residing_with,
)
from policyengine_uk.variables.household.income._householder_rent import (
    commercial_payer_to_head_only,
    hb_tenant_other_than_householder,
)


def has_other_family_non_dependant(benunit, period, include=True):
    """HB reg 3(2)(d)-(e) and (4). A commercial lodger is excluded for
    the person they pay but can reside with another joint tenant.
    """
    person = benunit.members
    outside = non_dependants_residing_with(
        benunit, period, include & person("is_non_dependant_of_household_head", period)
    )
    commercial = commercial_payer_to_head_only(person, period, housing_benefit=True)
    other_tenant = benunit.any(hb_tenant_other_than_householder(person, period))
    return (outside > 0) | (
        other_tenant & benunit.any(person.household.any(include & commercial))
    )


class housing_benefit_has_non_dependant(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a non-dependant residing with them (Housing Benefit)"
    documentation = (
        "Someone in this benefit unit who is neither a claimant or partner "
        "nor a child or young person (including one placed with the family "
        "as a foster child or for adoption), or, for a family liable for the "
        "household's rent (the household head's or a sharer's), anyone in "
        "the household who is a non-dependant (see "
        "is_non_dependant_of_household_head) and normally resides with it. "
        "Where the rent is shared, a non-dependant resides with each joint "
        "occupier that non_dependant_normally_resides_with gives, by default "
        "every one; a joint occupier's own family is never another's "
        "non-dependant, whatever its rent. A boarder's or lodger's family "
        "has none from the householder's household. A hospital patient of "
        "more than 52 weeks (is_hospital_patient_for_over_52_weeks) no "
        "longer resides with the claimant and is left out."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/13D",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/21",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/74",
        "https://assets.publishing.service.gov.uk/media/5a758238ed915d6faf2b38a2/lha-guidance-manual.pdf#page=33",
    )

    def formula(benunit, period, parameters):
        # HB Regs 2006 reg 3(1)-(2), (4) and reg 74(5).
        person = benunit.members
        in_unit = person("is_benefit_unit_non_dependant_for_legacy_benefits", period)
        age = person("age", period)
        # Reg 3(2)(c): a child or young person living with the claimant who
        # is not a member of the household by virtue of reg 21, such as one
        # placed with the claimant or partner as a foster child or for
        # adoption (reg 21(3)), is not a non-dependant.
        child_or_young_person = person(
            "is_child_or_young_person_for_housing_benefit", period
        ) | person("is_placed_child_or_young_person_for_housing_benefit", period)
        # Reg 74(7)(f): such a patient is "not residing with the claimant".
        patient = person("is_hospital_patient_for_over_52_weeks", period)
        resident = ~patient
        non_dependant = in_unit & ~child_or_young_person
        # Preserve the existing age convention unless the claim loses a
        # non-dependant. Under regs 3 and 13D a resident school leaver of
        # 16 can prevent the shared rate even though reg 74 charges nothing.
        left_out = person("is_care_leaver_outside_housing_benefit_family", period)
        sixteen = (age >= 16) & (age < 17) & ~left_out
        within_benefit_unit = benunit.any(non_dependant & resident & ~sixteen)
        if patient.any():
            lost_non_dependant = benunit.any(
                non_dependant & patient
            ) | has_other_family_non_dependant(benunit, period, patient)
            within_benefit_unit |= lost_non_dependant & benunit.any(
                non_dependant & resident & sixteen
            )
        return within_benefit_unit | has_other_family_non_dependant(
            benunit, period, resident
        )
