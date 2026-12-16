from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
)
from policyengine_uk.variables.household.demographic.highest_education import (
    EducationType,
)


def is_student_excluded_from_council_tax_reduction(person, period):
    """Whether the scheme excludes this person as a full-time student (Default
    Scheme Sch para 75(1)), who then can't claim on a shared liability and
    isn't counted among the people who share it (SI 2012/2885 Sch 1 para
    7(5)). The model takes a person in higher education as one, and a person
    in any education marked as on a full-time course."""
    in_education = person("current_education", period) != EducationType.NOT_IN_EDUCATION
    return person("in_HE", period) | (
        person("is_in_full_time_education", period) & in_education
    )


def shares_council_tax_with_head(person, period):
    """Liable residents in other families who can share a deduction."""
    return (
        ~person.benunit("benunit_contains_household_head", period)
        & person("council_tax_reduction_liable_person", period)
        & ~is_student_excluded_from_council_tax_reduction(person, period)
    )


def oxford_working_age_scheme(benunit, period):
    return is_oxford_working_age(
        benunit.household("local_authority", period),
        benunit.household("country", period),
        benunit("council_tax_reduction_pensioner", period),
    )


def joint_liability_part(benunit, period, joint_occupier=None, of_the_tax=False):
    """Each family's part of an amount split equally between the people
    jointly liable for the council tax: those people marked by
    ``joint_occupier``, or everyone in the household. ``of_the_tax`` is for
    the council tax. A partner can share the bill without sharing a
    non-dependant deduction."""
    person = benunit.members
    liable = person("council_tax_reduction_liable_person", period)
    if joint_occupier is not None:
        liable = liable & joint_occupier
    applicant_or_partner = person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    # Para 7(5): a student excluded from the scheme (Default Scheme Sch
    # para 75(1)) is not counted among those jointly liable with the
    # applicant. The applicant always counts.
    counted = liable & ~is_student_excluded_from_council_tax_reduction(person, period)
    counted_people = benunit.max(person.household.sum(counted))
    own_counted = benunit.sum(counted & applicant_or_partner)
    jointly_with_others = benunit.any(liable & applicant_or_partner) & (
        counted_people > own_counted
    )
    applicant_is_student = own_counted == 0
    oxford = oxford_working_age_scheme(benunit, period)
    if of_the_tax:
        # Oxford para. 41 leaves out "a partner of the applicant". Another
        # family's couple are both among the people jointly liable.
        excluded = oxford * max_(own_counted - 1, 0)
    else:
        # Oxford para 45 counts each liable couple once, even when the
        # household head applies alone. Merton para 30(5) and SI 2012/2885
        # Sch 1 para 8(5) exclude only liability through a partner. Infer
        # that when just one member of the couple is liable for rent.
        partners = counted & person("is_claimant_or_partner", period)
        couple = benunit.sum(partners) == 2
        one_tenant = (
            benunit.sum(partners & person("is_liable_for_household_rent", period)) == 1
        )
        family_head = person("is_benunit_head", period)
        couples = family_head & benunit.project(couple)
        excluded = benunit.max(
            person.household.sum(couples & benunit.project(one_tenant))
        )
        excluded = where(oxford, benunit.max(person.household.sum(couples)), excluded)
    divisor = counted_people - excluded + applicant_is_student
    return where(jointly_with_others, 1 / max_(divisor, 1), 1)


class council_tax_reduction_joint_liability_share(Variable):
    value_type = float
    entity = BenUnit
    label = "Share of the council tax for a jointly liable Council Tax Reduction claim"
    documentation = (
        "Where the claimant is jointly and severally liable for the council "
        "tax with people other than their partner, the council tax used for "
        "the maximum reduction is divided by the number of people jointly and "
        "severally liable, leaving out students excluded from the scheme, and "
        "a deduction for a non-dependant of two or more of them is apportioned "
        "equally between them. The people jointly liable are those the model "
        "treats as liable for the council tax "
        "(council_tax_reduction_liable_person), including adults explicitly "
        "identified as independent joint tenants. The model takes a person "
        "as an excluded full-time student if they are in higher education "
        "(in_HE), or in any education on a full-time course "
        "(is_in_full_time_education). Oxford's "
        "working-age scheme leaves the applicant's own partner out of the "
        "number the tax is divided by, and counts every couple once when it "
        "divides a deduction. Other schemes exclude a partner liable solely "
        "through the relationship from the deduction split. The model infers "
        "this when only one partner is liable for the household rent."
    )
    definition_period = YEAR
    unit = "/1"
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/section/6",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/9",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/75",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/77A",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/7",
        "https://www.legislation.gov.uk/uksi/2012/2885/schedule/1/paragraph/8",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/75",
        "https://www.legislation.gov.uk/wsi/2013/3029",
        "https://www.legislation.gov.uk/ssi/2021/249",
        "https://www.merton.gov.uk/sites/default/files/2026-03/Council%20Tax%20Reduction%20Scheme%20L%20B%20Merton%202026-27.pdf#page=58",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
    )

    def formula(benunit, period, parameters):
        return joint_liability_part(benunit, period, of_the_tax=True)
