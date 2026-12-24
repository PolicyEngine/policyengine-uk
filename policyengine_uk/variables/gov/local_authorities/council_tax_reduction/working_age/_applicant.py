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
    is_westminster_working_age,
)


def working_age_applicant_or_partner(person, period):
    """The applicant and partner whose means are assessed."""
    return person("is_council_tax_reduction_applicant_or_partner", period)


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
    Sch 3 paras 10 and 11 the other three councils' schemes repeat.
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


def disability_benefit_stopped_in_hospital(benunit, period):
    """Whether the disability premium is due because a hospital stay stopped
    the applicant's or partner's disability benefit.

    SSI 2021/249 Sch 1 para 12(1)(a)(iii) to (iiic); before April 2022, SSI
    2012/303 Sch 1 para 10(1)(a)(iii); WSI 2013/3029 Sch 7 para 10(1)(a)(iii)
    and (iv); Sch 3 para 10(1)(a)(iii) and (iv) of the London schemes.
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
    # The patient must be under pension age (WSI 2013/3029 Sch 7 para 9; SSI
    # 2021/249 Sch 1 para 11; Sch 3 para 9 of the London schemes). Since 20
    # June 2022 Scotland asks this of only one member of a couple. The model
    # keeps the stricter test because it cannot change an award: a couple with
    # one member over pension age is in the working-age scheme only with
    # Universal Credit, which rules the premium out below, or with a benefit
    # that already gives the full reduction.
    under_age = ~person("has_attained_state_pension_credit_qualifying_age", period)
    # Limited capability for work rules the premium out (SSI 2021/249 Sch 1
    # para 12(8); WSI 2013/3029 Sch 7 para 10(8); Sch 3 para 10(8) of the
    # London schemes). A hospital patient on Universal Credit is treated as
    # having it (UC Regs 2013 Sch 8 para 2). Welsh and London applicants on
    # Universal Credit have no premiums at all.
    excluded = benunit(
        "council_tax_reduction_working_age_has_universal_credit", period
    ) | benunit(
        "council_tax_reduction_applicant_has_limited_capability_for_work", period
    )
    return (
        benunit.any(patient & under_age)
        & hospital_premium_rules_apply(benunit, period)
        & ~excluded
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
        | disability_benefit_stopped_in_hospital(benunit, period),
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
