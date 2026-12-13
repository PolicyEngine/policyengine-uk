from policyengine_uk.model_api import *
from policyengine_uk.variables.gov.local_authorities.council_tax_reduction.config import (
    is_oxford_working_age,
)


def joint_liability_part(benunit, period, joint_occupier=None):
    """Each family's part of an amount split equally between the people
    jointly liable for the council tax: those in the families marked by
    ``joint_occupier``, or everyone in the household."""
    # SI 2012/2885 Sch 1 para 7(3)-(4) and para 8(5); the Welsh and
    # Scottish schemes have the same wording.
    person = benunit.members
    liable = person("council_tax_reduction_liable_person", period)
    if joint_occupier is not None:
        liable = liable & benunit.project(joint_occupier)
    liable_people = benunit.max(person.household.sum(liable))
    applicant_or_partner = person(
        "is_council_tax_reduction_applicant_or_partner", period
    )
    applicant_and_partner = benunit.sum(liable & applicant_or_partner)
    jointly_with_others = (applicant_and_partner > 0) & (
        liable_people > applicant_and_partner
    )
    # Para 7(5): a student excluded from the scheme (Default Scheme Sch
    # para 75(1)) is not counted among those jointly liable with the
    # applicant. The applicant always counts.
    counted = liable & ~person("in_HE", period)
    counted_people = benunit.max(person.household.sum(counted))
    applicant_is_student = benunit.sum(counted & applicant_or_partner) == 0
    # Oxford paras. 41 and 45 use one liability for a claim and a partner
    # whose liability arises through the relationship. Count one eligible
    # member of each such couple, plus each independent joint tenant.
    applicant_rank = person.get_rank(
        person.benunit,
        -person("age", period),
        condition=counted & applicant_or_partner,
    )
    oxford_counted = counted & (~applicant_or_partner | (applicant_rank == 0))
    oxford_people = benunit.max(person.household.sum(oxford_counted))
    oxford = is_oxford_working_age(
        benunit.household("local_authority", period),
        benunit.household("country", period),
        benunit("council_tax_reduction_pensioner", period),
    )
    divisor = where(oxford, oxford_people, counted_people) + applicant_is_student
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
        "identified as independent joint tenants. The model uses higher "
        "education as a proxy for an excluded full-time student. Oxford's "
        "working-age scheme counts the applicant and their partner as one "
        "where the partner is liable through the relationship. The other "
        "schemes use a share per liable person where there is joint liability "
        "with someone outside the applicant and partner."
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
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27",
    )

    def formula(benunit, period, parameters):
        return joint_liability_part(benunit, period)
