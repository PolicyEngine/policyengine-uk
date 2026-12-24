from policyengine_uk.model_api import *


class is_disregarded_for_council_tax_discount(Variable):
    value_type = bool
    entity = Person
    label = "Disregarded for the council tax discount"
    documentation = (
        "Whether this resident is left out of the count of residents behind "
        "the council tax discount (Schedule 1 to the Local Government Finance "
        "Act 1992 and, for Wales from 1 April 2026, Part 3 of the Council Tax "
        "(Discounts, Disregards and Exemptions) (Wales) Regulations 2026). "
        "The formula covers someone aged 18 or over in respect of whom another "
        "person is entitled to Child Benefit (paragraph 3; regulation 11 in "
        "Wales from April 2026), and someone whose severe mental impairment "
        "(paragraph 2) or student, apprentice, student nurse or youth trainee "
        "status (paragraph 4) has been verified in "
        "council_tax_liability_disregard_category. It also covers anyone in "
        "is_relevant_person_for_council_tax_exemption: students, their "
        "spouses and dependants without British citizenship, school leavers, "
        "and care leavers in Scotland and Wales are disregarded too. It doesn't infer that "
        "status from education stage, apprenticeship or a disability benefit, "
        "since each has further conditions. The other categories, such as "
        "resident carers, hospital and care home residents, and recent school "
        "leavers, count once has_other_council_tax_discount_disregard is "
        "supplied. No one is entitled to Child Benefit without a claim (Social "
        "Security Administration Act 1992 section 13(1)), so paragraph 3 "
        "needs would_claim_child_benefit. A claimant who elects not to be "
        "paid because of the High Income Child Benefit Charge stays entitled "
        "(section 13A), so child_benefit_opts_out doesn't end the disregard. "
        "Not modelled: a person for whom someone in another benefit unit is "
        "entitled to Child Benefit, such as an 18-year-old pupil with a "
        "child of their own, and a person for whom Child Benefit is not "
        "payable only because they are in local authority care. Supply "
        "has_other_council_tax_discount_disregard for them. The status describes the whole model year."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ukpga/1992/14/schedule/1",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/11",
        "https://www.legislation.gov.uk/ukpga/1992/14/section/79",
        "https://www.legislation.gov.uk/wsi/2026/8/made",
        "https://www.legislation.gov.uk/ukpga/1992/5/section/13",
        "https://www.legislation.gov.uk/ukpga/1992/5/section/13A",
    )

    def formula(person, period, parameters):
        category = person("council_tax_liability_disregard_category", period)
        categories = category.possible_values
        verified = (category == categories.SEVERELY_MENTALLY_IMPAIRED) | (
            category == categories.STUDENTS_ETC
        )
        minimum_age = parameters(
            period
        ).gov.local_authorities.council_tax.discounts.resident_minimum_age
        # Paragraph 3 turns on another person's entitlement, which needs a
        # claim (SSAA 1992 s.13(1)) but survives an election not to be paid
        # (s.13A).
        child_benefit_adult = (
            (person("age", period) >= minimum_age)
            & person("is_child_benefit_payable_for_person", period)
            & person.benunit("would_claim_child_benefit", period)
        )
        # Everyone whom the exemption treats as a student or similar is also
        # disregarded for the discount.
        relevant = person("is_relevant_person_for_council_tax_exemption", period)
        other = person("has_other_council_tax_discount_disregard", period)
        return verified | child_benefit_adult | relevant | other
