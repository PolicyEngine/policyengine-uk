from policyengine_uk.model_api import *


class has_non_dependant_for_severe_disability_premium(Variable):
    value_type = bool
    entity = BenUnit
    label = "Has a non-dependant who blocks the severe disability premium"
    documentation = (
        "Shared baseline test for a non-dependant aged 18 or over normally "
        "residing with the claimant, which bars the working-age and pension-age "
        "Housing Benefit severe disability premiums. Covered GB/NI working-age "
        "and existing GB pension-age Housing Benefit apply their couple-only "
        "hospital-deemed resident exception downstream in "
        "housing_benefit_severe_disability_premium; "
        "that exception does not change this shared baseline. Non-dependants who "
        "receive a severe disability premium qualifying benefit, or who are "
        "blind, are ignored. So is a hospital patient of more than 52 weeks "
        "(is_hospital_patient_for_over_52_weeks), who no longer resides with "
        "the claimant. Every other household member aged 18 or over is "
        "treated as a non-dependant unless they are in the claimant's family: "
        "the claimant, their partner, and children and qualifying young "
        "persons (the Child Benefit definition that the Regulations' "
        "'young person' uses). A 19-year-old is a young person only if their "
        "course started, or they enrolled or were accepted, before 19 "
        "(age_started_or_accepted_current_education_or_training; unknown "
        "counts as not met). The Regulations' exclusion of young people who "
        "claim benefits themselves (HB Regs reg 19(2), IS Regs reg 14(2)) is "
        "approximated by receives_benefits_in_own_right. Their exclusion of "
        "a young person to whom section 6 of the Children (Leaving Care) Act "
        "2000 applies (HB Regs reg 19(2)(c), IS Regs reg 14(2)(c)) is not "
        "modelled. The people in section 6(2)(a) to (bb) are children aged 16 "
        "or 17, below the non-dependant age, so for them the omission cannot "
        "change the premium; the people prescribed under section 6(4) "
        "(looked after in Scotland) are also under 18 (S.I. 2004/747 reg "
        "2(2)(a)). The care-leaver bursary and current local-authority care "
        "inputs do not identify the historical care status needed for "
        "section 6. Joint or separately landlord-liable occupiers can be "
        "excluded through the explicit, false-default "
        "severe_disability_premium_joint_occupier_exclusion_applies input. "
        "The caller must establish the relevant conditions for every other "
        "modelled liable claimant or partner, relative to this family and "
        "year, for every applicable programme using this shared test. This "
        "includes the different Housing Benefit reg 9 and Income Support "
        "close-relative/history conditions; unknown facts or a partial subset "
        "leave the input false. Rent liability alone never establishes it. "
        "Only a family with a modelled liable claimant or partner uses the "
        "assertion. Other family members and non-paying adults retain their "
        "existing treatment. The model cannot infer co-ownership, commercial "
        "lodger or landlord arrangements, or carers engaged by a charity, "
        "apply the 12-week rule for someone who moves in to care "
        "(IS, ESA and JSA only), or treat someone as blind for 28 weeks after "
        "regaining their sight."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/213/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/213/schedule/3/paragraph/14",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/3",
        "https://www.legislation.gov.uk/uksi/2006/214/regulation/19",
        "https://www.legislation.gov.uk/uksi/2006/214/schedule/3/paragraph/6",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/3",
        "https://www.legislation.gov.uk/uksi/1987/1967/regulation/14",
        "https://www.legislation.gov.uk/uksi/1987/1967/schedule/2/paragraph/13",
        "https://www.legislation.gov.uk/ukpga/2000/35/section/6",
        "https://www.legislation.gov.uk/uksi/2004/747/regulation/2",
    )

    def formula(benunit, period, parameters):
        return severe_disability_non_dependant(benunit, period, parameters)


def counts_for_severe_disability_premium(person, period, parameters):
    """Whether a resident outside the claimant's family bars the premium: an
    adult who neither receives a qualifying benefit nor is blind. A hospital
    patient of more than 52 weeks no longer resides with the claimant."""
    p = parameters(period).gov.dwp.disability_premia
    return (
        (person("age", period) >= p.severe_non_dependant_age)
        & ~person("receives_severe_disability_premium_qualifying_benefit", period)
        & ~person("is_blind", period)
        & ~person("is_hospital_patient_for_over_52_weeks", period)
    )


def severe_disability_non_dependant(benunit, period, parameters, *, excluded=None):
    """Count other residents after any programme-specific exclusions."""
    person = benunit.members
    counted = counts_for_severe_disability_premium(person, period, parameters)
    if excluded is not None:
        counted &= ~excluded
    # The claimant's family is never a non-dependant (HB Regs reg 3(2)(a);
    # "young person" is a Child Benefit qualifying young person, reg 19).
    family = person("is_claimant_or_partner", period) | person(
        "is_child_or_qualifying_young_person_for_child_benefit", period
    )
    # Counted residents of the household, less the claimant's family.
    in_household = benunit.max(person.household.sum(counted))
    ordinary_blocker = in_household > benunit.sum(counted & family)

    liable = person("is_liable_for_household_rent", period)
    apply_occupier_exclusion = benunit(
        "severe_disability_premium_joint_occupier_exclusion_applies", period
    ) & benunit.any(liable)
    # The assertion is relative to this family and year. It is never
    # inferred from rent liability or another family's assertion.
    # Own liable claimants and partners are already family: removing
    # them from both counts cancels exactly, leaving only other liable
    # claimants and partners excluded. Non-family adults remain counted.
    counted_after_exclusion = counted & ~liable
    filtered_in_household = benunit.max(person.household.sum(counted_after_exclusion))
    filtered_blocker = filtered_in_household > benunit.sum(
        counted_after_exclusion & family
    )
    return where(apply_occupier_exclusion, filtered_blocker, ordinary_blocker)
