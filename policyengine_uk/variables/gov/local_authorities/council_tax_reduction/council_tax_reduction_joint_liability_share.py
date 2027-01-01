from policyengine_uk.model_api import *
from policyengine_uk.utils.benefit_unit import occupied_value
from policyengine_uk.variables.gov.dwp.housing_benefit.non_dep_deduction._non_dependants import (
    is_on_legacy_income_related_benefit,
)
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_england_pensioner_scheme,
    is_kingston_upon_thames_area,
    is_merton_area,
    is_newham_area,
    is_newham_working_age,
    is_oxford_working_age,
)
from policyengine_uk.utils.state_pension import split_amount_rows
from policyengine_uk.utils.supplied_inputs import latest_supplied_input_period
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


def confirmed_full_time_student(person, period):
    return is_full_time_ctr_student(person, period) & person(
        "is_in_full_time_education", period
    )


def _default_scheme_excludes_student(person, period):
    """SI 2012/2886 Sch paras 3(2), 74 and 75(1)(a)."""
    # Enrolment alone can include part-time courses. For shared liability
    # require higher education or confirmation that the course is full time.
    # In Newham somebody in higher education who is entered as not in full-time
    # education also counts in a pensioner's divisor (SI 2012/2885 Sch 1 para
    # 7(5)). Most students there are full-time, so without an entry they are.
    part_time = is_newham_area(
        person.household("local_authority", period), person.household("country", period)
    )
    full_time = "is_in_full_time_education"
    # The latest entry that the year's value can come from: one that starts by
    # its first day.
    entered = latest_supplied_input_period(person, full_time, period.offset(1, "day"))
    if entered is not None:
        # Only the people who have an entry themselves, not all of the simulation.
        # An entry for an earlier year holds until the next one.
        part_time = part_time & split_amount_rows(
            person, full_time, entered, person(full_time, period)
        )
    else:
        part_time = np.zeros_like(part_time)
    student = confirmed_full_time_student(person, period) | (
        person("in_HE", period) & ~part_time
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
    # Newham paras 24 and 29(5) refer to para 75, which is blank.
    newham = is_newham_area(
        person.household("local_authority", period),
        person.household("country", period),
    )
    if not (excluded & newham).any():
        return excluded
    pensioner = person.benunit("council_tax_reduction_pensioner", period)
    return excluded & ~(newham & ~pensioner)


def shares_council_tax_with_head(person, period):
    """Other liable occupiers, including students who cannot bear a deduction."""
    return ~person.benunit("benunit_contains_household_head", period) & person(
        "council_tax_reduction_liable_person", period
    )


def holds_interest_in_the_home(person, period):
    """An entered interest under LGFA 1992 s 6(2)(a)-(d), not mere residence."""
    interest = person("council_tax_resident_interest", period)
    interests = interest.possible_values
    return (interest != interests.UNKNOWN) & (interest != interests.RESIDENT_ONLY)


def resident_interest_rank(interest):
    """LGFA 1992 s 6(2)(a)-(e), in order of precedence."""
    interests = interest.possible_values
    return np.select(
        [
            interest == interests.FREEHOLDER,
            interest == interests.NON_INFERIOR_LEASEHOLDER,
            interest == interests.STATUTORY_SECURE_OR_INTRODUCTORY_TENANT,
            interest == interests.CONTRACTUAL_LICENSEE,
            interest == interests.RESIDENT_ONLY,
        ],
        [1, 2, 3, 4, 5],
        default=99,
    )


def independent_partner_deductions(benunit, period):
    """SI 2012/2885 Sch 1 para 8(5), Merton 30(5), Kingston 30A(5)
    and Newham 30B(5).

    Use the verified local schemes from 2025-26 and carry the latest
    rules forward for projections, as for the deduction rates.
    """
    person = benunit.members
    partners = (
        person("is_claimant_or_partner", period)
        & person("council_tax_reduction_liable_person", period)
        & holds_interest_in_the_home(person, period)
    )
    couple = benunit.sum(partners) > 1
    shared_home = benunit.any(person.household.any(benunit.project(couple)))
    country = benunit.household("country", period)
    area = benunit.household("local_authority", period)
    pensioner = benunit("council_tax_reduction_pensioner", period)
    local = (
        is_merton_area(area, country)
        | is_newham_area(area, country)
        | is_kingston_upon_thames_area(area, country)
    )
    return shared_home & (
        is_england_pensioner_scheme(country, pensioner)
        | ((period.start.year >= 2025) & local)
    )


def liable_only_as_spouse(person, period, *, compare_ranks=False):
    """Liability under LGFA 1992 s 9 (ss 77 and 77A in Scotland) alone, as
    entered or inferred from a partner's superior interest."""
    interest = person("council_tax_resident_interest", period)
    liable = person("council_tax_reduction_liable_person", period)
    applicant = person("is_claimant_or_partner", period)
    partner_holds = person.benunit.any(
        applicant & holds_interest_in_the_home(person, period)
    )
    subordinate = interest == interest.possible_values.RESIDENT_ONLY
    if compare_ranks:
        rank = resident_interest_rank(interest)
        best = person.benunit.min(where(applicant & liable, rank, 99))
        subordinate = subordinate | ((rank < 99) & (rank > best))
    return liable & (
        person("council_tax_liable_only_as_spouse", period)
        | (applicant & subordinate & partner_holds)
    )


def _partners_hold_equal_interests(benunit, period, partners):
    """Whether both partners are liable under LGFA 1992 s 6(3), because
    each holds the same class of interest in the home."""
    person = benunit.members
    rank = resident_interest_rank(person("council_tax_resident_interest", period))
    partners = partners & holds_interest_in_the_home(person, period)
    first = benunit.min(where(partners, rank, 99))
    return benunit.sum(partners & (rank == benunit.project(first))) > 1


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
        return occupied_value(benunit, count)

    counted_people = household_count(liable)
    own_people = (
        liable & applicant_or_partner & (~excluded_student | benunit.project(newham))
    )
    own_counted = benunit.sum(own_people)
    jointly_with_others = benunit.any(liable & applicant_or_partner) & (
        counted_people > own_counted
    )
    applicant_is_student = own_counted == 0
    oxford = oxford_working_age_scheme(benunit, period)
    # Oxford paras 41 and 45 exclude only this applicant's own partner.
    # Other liable couples count as two people even if they also apply.
    own_partner = max_(own_counted - 1, 0)
    if of_the_tax:
        excluded = oxford * own_partner
    else:
        # The other schemes exclude liability solely under LGFA
        # s 9 or ss 77 and 77A (Merton para 30(5), SSI 2021/249 reg 90(5)).
        spouse_only = liable & liable_only_as_spouse(person, period)
        independent = independent_partner_deductions(benunit, period)
        excluded = where(oxford, own_partner, household_count(spouse_only))
        if independent.any():
            # Count spouses under the scheme of the claim, even when
            # the spouses themselves claim under a different scheme.
            ranked = liable & liable_only_as_spouse(person, period, compare_ranks=True)
            excluded = where(independent, household_count(ranked), excluded)
        if joint_occupier is not None or independent.any():
            # Two owners who are a couple are two liable persons under para
            # 8(5). Without their interests, one can be liable under s 9 alone,
            # so a couple who are the only hosts bear the whole deduction.
            jointly_with_others = jointly_with_others | (
                (independent | (joint_occupier is not None))
                & _partners_hold_equal_interests(benunit, period, own_people)
            )
    divisor = counted_people - excluded + applicant_is_student
    share = where(jointly_with_others, 1 / max_(divisor, 1), 1)
    if of_the_tax:
        # An excluded tenant has no share, even if the other tenant
        # is now solely liable. Keep the deduction calculation separate.
        area = is_newham_area(
            benunit.household("local_authority", period),
            benunit.household("country", period),
        )
        tenant = benunit("benunit_contains_household_head", period) | benunit(
            "liable_for_share_of_household_rent", period
        )
        excluded_unit = (
            tenant & ~benunit.any(liable & applicant_or_partner) & (counted_people > 0)
        )
        share = where(area & excluded_unit, 0, share)
    return share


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
        "Newham’s working-age scheme counts liable students. In Newham "
        "somebody in higher education who is entered as not in full-time "
        "education (is_in_full_time_education) counts as part-time. "
        "Pensioner claims in Newham follow the national student exclusion. "
        "Oxford’s working-age scheme counts the applicant and their own "
        "partner once when dividing the bill (paragraph 41) and a shared "
        "non-dependant deduction (paragraph 45). Each claim counts other "
        "jointly liable people separately, even if they apply as a couple. "
        "The model reads ‘spouse or civil partner’ in paragraph 45 to include "
        "couples living together as if married or civil partners. "
        "Other schemes count a person liable solely through marriage or civil "
        "partnership for the bill and leave them out of the deduction divisor "
        "when council_tax_liable_only_as_spouse is true, or when they have no "
        "interest in the home (council_tax_resident_interest) and their partner "
        "has one. For English pensioners and, from 2025-26, working-age "
        "claims in Merton, Kingston upon Thames and Newham, a lower-ranking "
        "partner also leaves the deduction divisor. Two liable partners "
        "with equal property interests share a deduction even when they "
        "alone are liable for the bill."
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
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/1#section7",
    )

    def formula(benunit, period, parameters):
        return joint_liability_part(benunit, period, of_the_tax=True)
