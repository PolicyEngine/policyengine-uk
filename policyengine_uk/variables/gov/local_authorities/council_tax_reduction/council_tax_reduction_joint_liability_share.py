from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    is_on_legacy_income_related_benefit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_newham_working_age,
    is_oxford_working_age,
)
from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)


def is_full_time_student_non_dep(person, period):
    """Housing Benefit uses enrolment as its proxy for full-time study."""
    return (person("current_education", period) != EducationType.NOT_IN_EDUCATION) | (
        person("in_HE", period)
    )


def is_full_time_ctr_student(person, period):
    # Merton paras 30(7)(c) and 73. A full-time course in further education
    # also counts when the level is supplied only through in_FE.
    return is_full_time_student_non_dep(person, period) | (
        person("in_FE", period) & person("is_in_full_time_education", period)
    )


def _default_scheme_excludes_student(person, period):
    """SI 2012/2886 Sch paras 3(2), 74 and 75(1)(a)."""
    # Enrolment alone can include part-time courses. For shared liability
    # require higher education or confirmation that the course is full time.
    student = is_full_time_ctr_student(person, period) & (
        person("in_HE", period) | person("is_in_full_time_education", period)
    )
    if not student.any():
        return student
    # The student must reach Pension Credit age personally. For the
    # applicant and partner the claim already tests both partners' benefits.
    pension_age = person("has_attained_state_pension_credit_qualifying_age", period)
    if not (student & pension_age).any():
        return student
    applicant_or_partner = person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    pensioner = pension_age & person.benunit("council_tax_reduction_pensioner", period)
    # An independent tenant in the same unit has their own benefit status.
    independent = student & pension_age & ~applicant_or_partner
    if independent.any():
        own_benefit = is_on_legacy_income_related_benefit(person, period) | (
            person("is_uc_single_or_joint_claimant", period)
            & person.benunit("is_uc_entitled", period)
        )
        pensioner = where(independent, ~own_benefit, pensioner)
    return student & ~pensioner


def is_student_excluded_from_council_tax_reduction(person, period):
    """Use the scheme of the student's benefit unit to test their exclusion."""
    excluded = _default_scheme_excludes_student(person, period)
    if not excluded.any():
        return excluded
    # Newham paras 24 and 29(5) refer to para 75, which is blank.
    return excluded & ~is_newham_working_age(
        person.household("local_authority", period),
        person.household("country", period),
        person.benunit("council_tax_reduction_pensioner", period),
    )


def shares_council_tax_with_head(person, period):
    """Other liable occupiers, including students who cannot bear a deduction."""
    return ~person.benunit("benunit_contains_household_head", period) & person(
        "council_tax_reduction_liable_person", period
    )


def oxford_working_age_scheme(benunit, period):
    return is_oxford_working_age(
        benunit.household("local_authority", period),
        benunit.household("country", period),
        benunit("council_tax_reduction_pensioner", period),
    )


def joint_liability_part(benunit, period, joint_occupier=None, of_the_tax=False):
    """Use the scheme of the claim being assessed to decide which students
    count when splitting the bill or a deduction. Split the amount among
    those jointly liable in the household, limited to the people marked by
    ``joint_occupier`` if supplied. ``of_the_tax`` is for the council tax.
    A partner can share the bill without sharing a non-dependant
    deduction."""
    # SI 2012/2885 Sch 1 para 7(3)-(4) and para 8(5); the Welsh and
    # Scottish schemes have the same wording.
    person = benunit.members
    liable = person("council_tax_reduction_liable_person", period)
    if joint_occupier is not None:
        liable = liable & joint_occupier
    applicant_or_partner = person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    # Newham paras 24, 29(5) and 75 count all liable students for a
    # working-age claim. A pensioner in the same home uses the national
    # exclusion under SI 2012/2885 reg 14(2) and Sch 1 para 7(5).
    newham = is_newham_working_age(
        benunit.household("local_authority", period),
        benunit.household("country", period),
        benunit("council_tax_reduction_pensioner", period),
    )
    excluded_student = _default_scheme_excludes_student(person, period)

    def household_count(people):
        count = benunit.max(person.household.sum(people & ~excluded_student))
        if newham.any():
            count = where(newham, benunit.max(person.household.sum(people)), count)
        return count

    counted_people = household_count(liable)
    own_counted = benunit.sum(
        liable & applicant_or_partner & (~excluded_student | benunit.project(newham))
    )
    jointly_with_others = benunit.any(liable & applicant_or_partner) & (
        counted_people > own_counted
    )
    applicant_is_student = own_counted == 0
    oxford = oxford_working_age_scheme(benunit, period)
    if of_the_tax:
        # Oxford para 41 leaves out the applicant's own partner for the bill.
        own_partner = max_(own_counted - 1, 0)
        excluded = oxford * own_partner
    else:
        # Oxford para 45 counts a couple once only if they apply.
        applying_couple = (
            (own_counted == 2)
            & benunit("council_tax_reduction_claimant_benunit", period)
            & benunit("would_claim_council_tax_reduction", period)
        )
        couple_head = person("is_benunit_head", period) & benunit.project(
            applying_couple
        )
        # The other schemes exclude liability solely under LGFA
        # s 9 or ss 77 and 77A (Merton para 30(5), SSI 2021/249 reg 90(5)).
        spouse_only = liable & person("council_tax_liable_only_as_spouse", period)
        excluded = where(
            oxford,
            benunit.max(person.household.sum(couple_head)),
            household_count(spouse_only),
        )
    divisor = counted_people - excluded + applicant_is_student
    return where(jointly_with_others, 1 / max_(divisor, 1), 1)


class council_tax_reduction_joint_liability_share(Variable):
    value_type = float
    entity = BenUnit
    label = "Share of the council tax for a jointly liable Council Tax Reduction claim"
    documentation = (
        "When people outside the applicant and partner share council tax "
        "liability, each claim covers one share of the bill. The divisor "
        "counts liable people, including independent joint tenants, and "
        "leaves out excluded full-time students. The model counts higher "
        "education (in_HE) and confirmed full-time study recorded through "
        "current_education or in_FE as full-time study. A student must reach "
        "Pension Credit age personally and meet the benefit conditions to "
        "count as a pensioner. For a full-time student of Pension Credit age "
        "who is an independent tenant, the model checks only their own "
        "benefits and misses any benefits paid to their partner. For an "
        "applicant or partner who studies full time, "
        "council_tax_reduction_pensioner can ignore a Universal Credit award "
        "when all claimants have reached Pension Credit age, even outside the "
        "statutory exceptions. For an independent tenant, the model does not "
        "disregard Universal Credit awards under regulation 60A or during the "
        "relevant period (Merton paragraph 3(3)). "
        "Newham’s working-age scheme counts students. "
        "Pensioner claims in Newham follow the national student exclusion. "
        "Oxford’s working-age scheme leaves out only the applicant’s own "
        "partner for the bill. The model reads ‘spouse or civil partner’ in "
        "Oxford paragraph 45 to include couples living together as if married "
        "or civil partners. When both partners would count towards a deduction, "
        "Oxford counts them once in every claim if they apply for Council Tax "
        "Reduction and separately if they do not. "
        "Other schemes count a person liable solely through marriage or civil "
        "partnership for the bill and leave them out of the deduction divisor "
        "when council_tax_liable_only_as_spouse is true."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/75",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77A",
        "https://www.legislation.gov.uk/uksi/2012/2885/regulation/14",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/3",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/74",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/75",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf#page=58",
        "https://www.newham.gov.uk/downloads/file/8575/council-tax-reduction-scheme-202526",
        "https://www.newham.gov.uk/downloads/file/10753/council-tax-reduction-scheme-2026",
        "https://www.legislation.gov.uk/wsi/2013/3029",
        "https://www.legislation.gov.uk/ssi/2021/249",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
    )

    def formula(benunit, period, parameters):
        return joint_liability_part(benunit, period, of_the_tax=True)
