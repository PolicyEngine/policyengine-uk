"""Who the working-age council tax reduction assessment covers.

The applicant is the person liable for the council tax, and the means test
covers the applicant and their partner (SSI 2021/249 reg 36; WSI 2013/3029
Sch 6 para 7): is_council_tax_reduction_applicant_or_partner. Where the
household head is liable but is not the benefit unit's claimant or partner
(council_tax_reduction_head_applies_alone), the head applies as a single
person with no partner or children. Income Support, income-based JSA,
income-related ESA and tax credits follow the benefit unit's family.
Universal Credit follows its single or joint claimants.
"""

from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_kingston_upon_thames_working_age,
    is_merton_working_age,
    is_newham_working_age,
    is_scotland_scheme,
    is_westminster_working_age,
    uses_pre_2022_scottish_ctr,
)


def working_age_applicant_or_partner(person, period):
    """The applicant and partner whose means are assessed."""
    return person("is_council_tax_reduction_applicant_or_partner", period)


def possible_applicants(benunit, period):
    """Who may be the applicant: the liable person named with
    is_council_tax_reduction_applicant, or each liable partner where exactly
    one isn't named, because a couple may choose who applies.

    Only a person liable for the council tax can apply, so a partner under 18
    can't.
    """
    person = benunit.members
    liable = working_age_applicant_or_partner(person, period) & person(
        "council_tax_reduction_liable_person", period
    )
    named = liable & person("is_council_tax_reduction_applicant", period)
    one_named = benunit.project(benunit.sum(named) == 1)
    return liable & (named | ~one_named)


def applicant_family(benunit, period):
    """Whether the benefit unit's partner, children and awards are the
    applicant's: false where the household head applies alone."""
    return ~benunit("council_tax_reduction_head_applies_alone", period)


def working_age_counted_tax_credits(benunit, period):
    """Tax credits included in the applicant family's unearned income.

    Wales still counts Working Tax Credit in full; #2932 tracks its separate
    disregard. Share the counted amount with the childcare calculation.
    """
    return applicant_family(benunit, period) * add(
        benunit, period, ["working_tax_credit", "child_tax_credit"]
    )


def ctr_applicant_is_uc_claimant(benunit, period):
    """Whether the CTR applicant or their partner owns the UC assessment."""
    person = benunit.members
    return benunit.any(
        person("is_council_tax_reduction_applicant_or_partner", period)
        & person("is_uc_single_or_joint_claimant", period)
    )


def working_age_child(person, period):
    """A child or young person in the applicant's family, under the scheme's
    own young person definition (the Universal Credit one in Scotland's
    working-age scheme from 2022-23, Child Benefit's elsewhere)."""
    return person(
        "is_child_or_young_person_for_council_tax_reduction", period
    ) & ~person.benunit("council_tax_reduction_head_applies_alone", period)


def working_age_couple(benunit, period):
    return applicant_family(benunit, period) & benunit("is_couple", period)


def working_age_lone_parent(benunit, period):
    return applicant_family(benunit, period) & benunit(
        "is_council_tax_reduction_lone_parent", period
    )


def hospital_premium_rules_apply(benunit, period):
    """Whether a working-age scheme covers the family whose disability and
    severe disability premiums go on during a hospital stay.

    Scotland, Wales, Merton, Kingston upon Thames, Newham and Westminster.
    Westminster bases its scheme on the Default Scheme (SI 2012/2886), whose
    Sch 3 paras 10 and 11 the other three councils' schemes follow.
    """
    area = benunit.household("local_authority", period)
    country = benunit.household("country", period)
    pensioner = benunit("council_tax_reduction_pensioner", period)
    return (
        benunit("council_tax_reduction_devolved_working_age", period)
        | is_merton_working_age(area, country, pensioner)
        | is_kingston_upon_thames_working_age(area, country, pensioner)
        | is_newham_working_age(area, country, pensioner)
        | is_westminster_working_age(area, country, pensioner)
    )


def _applicant_with_universal_credit_keeps_premium(
    benunit, period, parameters, patient, under_age
):
    """Whether a Scottish family with Universal Credit still gets the disability
    premium for a hospital patient.

    SSI 2021/249 Sch 1 para 12(8) looks at the applicant's limited capability for
    work, and at the partner's only where the partner has the award or shares a
    joint one. A patient with an award is treated as having limited capability
    (UC Regs 2013 Sch 8 para 2). So the premium is due only where the applicant
    alone has the award, their partner is the patient, and the applicant doesn't
    have limited capability for work. That happens where the patient can't be a
    joint claimant (uc_is_ineligible_partner). If no applicant is named, the
    couple choose who applies.

    A joint award shut the patient's partner out only from 3 November 2022 (SSI
    2022/271). The model applies that to the whole of 2022-23.
    """
    person = benunit.members
    applicant_or_partner = working_age_applicant_or_partner(person, period)
    has_award = applicant_or_partner & person("is_uc_single_or_joint_claimant", period)
    can_apply = possible_applicants(benunit, period)
    limited_capability = (
        patient
        | person("uc_limited_capability_for_work", period)
        | person("uc_limited_capability_for_WRA", period)
        | person("has_own_esa_award", period)
    )
    partner_is_patient = patient & ~has_award
    # Since 20 June 2022 only one of the couple need be under pension age (para
    # 11(b)), and the one with the award is. The model reads 30 April.
    if period.start.year < 2023:
        partner_is_patient = partner_is_patient & under_age
    return (
        is_scotland_scheme(benunit.household("country", period))
        & ~uses_pre_2022_scottish_ctr(benunit, period, parameters)
        & benunit.any(has_award & can_apply & ~limited_capability)
        & benunit.any(partner_is_patient)
    )


def applicants_with_hospital_premium(benunit, period):
    """Which possible applicants meet the disability premium's hospital
    condition, before their limited capability for work is looked at.

    A stay that stopped the applicant's or their partner's benefit counts,
    whichever of them applies: SSI 2021/249 Sch 1 para 12(1)(a)(iii) to (iiic);
    before April 2022, SSI 2012/303 Sch 1 para 10(1)(a)(iii); WSI 2013/3029
    Sch 7 para 10(1)(a)(iii); Sch 3 para 10(1)(a)(iii) of the London schemes.
    Outside Scotland, Personal Independence Payment is different: it must have
    stopped "as a consequence of the applicant becoming a patient" (head (iv) of
    the Welsh and London paragraphs), and only a person's own stay stops it
    (Welfare Reform Act 2012 s.86). So the patient must be the applicant.
    """
    person = benunit.members
    # The patient must be under pension age (WSI 2013/3029 Sch 7 para 9; SSI
    # 2021/249 Sch 1 para 11; Sch 3 para 9 of the London schemes). Since 20
    # June 2022 Scotland asks this of only one member of a couple. Without
    # Universal Credit the model keeps the stricter test because it cannot
    # change an award: a couple with one member over pension age is then in the
    # working-age scheme only with a benefit that already gives the full
    # reduction.
    could_be_patient = working_age_applicant_or_partner(person, period) & ~person(
        "has_attained_state_pension_credit_qualifying_age", period
    )
    aa_or_dla = could_be_patient & person(
        "would_receive_aa_or_dla_care_but_for_hospital_stay", period
    )
    pip_or_scottish = could_be_patient & person(
        "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
        period,
    )
    scotland = is_scotland_scheme(person.household("country", period))
    either_partner = benunit.any(aa_or_dla | (pip_or_scottish & scotland))
    return possible_applicants(benunit, period) & (
        benunit.project(either_partner) | pip_or_scottish
    )


def disability_benefit_stopped_in_hospital(benunit, period, parameters):
    """Whether the disability premium is due because a hospital stay stopped
    the applicant's or partner's disability benefit.

    One person must meet every condition on the applicant. A couple may choose
    who applies (SI 2012/2885 Sch 8 para 4(1); WSI 2013/3029 Sch 13 para 1(1)),
    so where nobody is named the premium is due if it would be with either
    liable partner as the applicant.
    """
    person = benunit.members
    patient = working_age_applicant_or_partner(person, period) & (
        person("would_receive_aa_or_dla_care_but_for_hospital_stay", period)
        | person(
            "would_receive_pip_adp_padp_or_scottish_adult_dla_but_for_hospital_stay",
            period,
        )
    )
    if not patient.any():
        return benunit.any(patient)
    under_age = ~person("has_attained_state_pension_credit_qualifying_age", period)
    # Limited capability for work rules the premium out (SSI 2021/249 Sch 1
    # para 12(8); WSI 2013/3029 Sch 7 para 10(8); Sch 3 para 10(8) of the
    # London schemes). Welsh and London applicants on Universal Credit have no
    # premiums at all.
    patient_counts = where(
        benunit("council_tax_reduction_working_age_has_universal_credit", period),
        _applicant_with_universal_credit_keeps_premium(
            benunit, period, parameters, patient, under_age
        ),
        benunit.any(applicants_with_hospital_premium(benunit, period)),
    )
    return (
        patient_counts
        & hospital_premium_rules_apply(benunit, period)
        & ~benunit(
            "council_tax_reduction_applicant_has_limited_capability_for_work", period
        )
    )


def working_age_adult_premium_conditions(benunit, period, parameters):
    """Whether the applicant's family qualifies for the disability, enhanced
    disability and severe disability premiums, and whether the severe
    disability premium is at the double rate.

    Who qualifies follows the model's legacy disability premium, with Council
    Tax Reduction's own enhanced disability premium condition
    (council_tax_reduction_enhanced_disability_premium) and severe disability
    premium family test (council_tax_reduction_severe_disability_premium).
    Where the household head applies alone, the conditions are the head's own
    as a single person, as in council_tax_reduction_premiums. The disability
    premium also counts a benefit that stopped in hospital
    (disability_benefit_stopped_in_hospital).
    """
    dwp = parameters(period).gov.dwp.disability_premia
    disability = benunit("disability_premium", period) > 0
    enhanced = benunit("council_tax_reduction_enhanced_disability_premium", period) > 0
    severe_weekly = (
        benunit("council_tax_reduction_severe_disability_premium", period)
        / WEEKS_IN_YEAR
    )
    severe = severe_weekly > 0
    # The legacy variable pays either the single or the double rate; follow
    # whichever it chose.
    severe_double = severe_weekly > (dwp.severe_single + dwp.severe_couple) / 2

    head_applies_alone = ~applicant_family(benunit, period)
    person = benunit.members
    head = working_age_applicant_or_partner(person, period) & benunit.project(
        head_applies_alone
    )

    def head_has(condition):
        return benunit.any(head & condition)

    # The severe disability premium's non-dependants, as in
    # council_tax_reduction_premiums: every resident aged 18 or over outside
    # the head's family (the head alone) who neither receives a qualifying
    # benefit nor is blind.
    counted = (
        (person("age", period) >= dwp.severe_non_dependant_age)
        & ~person("receives_severe_disability_premium_qualifying_benefit", period)
        & ~person("is_blind", period)
    )
    others_counted = benunit.max(person.household.sum(counted)) - benunit.sum(
        counted & head
    )
    head_severe = head_has(
        person("receives_severe_disability_premium_qualifying_benefit", period)
        & ~person("is_cared_for_by_carer_benefit_recipient", period)
    ) & (others_counted == 0)
    head_disabled = head_has(
        person("is_disabled_for_benefits", period)
        | (person("adult_disability_payment", period) > 0)
        | (person("child_disability_payment", period) > 0)
    )
    return (
        where(head_applies_alone, head_disabled, disability)
        | disability_benefit_stopped_in_hospital(benunit, period, parameters),
        where(
            head_applies_alone,
            head_has(
                person(
                    "meets_council_tax_reduction_enhanced_disability_premium_condition",
                    period,
                )
            ),
            enhanced,
        ),
        where(head_applies_alone, head_severe, severe),
        ~head_applies_alone & severe_double,
    )
