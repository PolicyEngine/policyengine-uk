from policyengine_uk.model_api import *


class student_grant_counted_for_benefits(Variable):
    value_type = float
    entity = Person
    label = "Student grant for a course year that means tests count"
    documentation = (
        "The part of a student's grants for one course year that Universal "
        "Credit counts as student income, before any disregard. Until 1 April "
        "2024, Universal Credit counted Scotland's young student's bursary "
        "as part of the student loan (reg. 68(7)). For those periods enter "
        "it in student_loan_counted_for_benefits and leave it out here. "
        "For a student "
        "who has a student or postgraduate loan, or could get one by taking "
        "reasonable steps, enter only amounts for rent that the award's "
        "housing costs element covers and amounts to maintain another person "
        "whom the award includes (Universal Credit Regulations 2013 reg. "
        "68(3)); reg. 71 adds these to a student loan and does not mention "
        "adding them to a postgraduate loan, so with one enter nil here: the "
        "model adds whatever is entered. For any other student, enter the "
        "whole grant less payments for tuition or examination fees, the "
        "student's disability, residential study away from the college, a "
        "home kept elsewhere "
        "(unless the housing costs element covers it), another person whom "
        "the award leaves out, books and equipment, travel to the course, and "
        "childcare (reg. 70). For every student, leave out payments that help "
        "people under 21 to complete a course that isn't advanced education, "
        "such as Education Maintenance Allowance and the 16 to 19 Bursary Fund "
        "(reg. 68(7)), and training allowances (reg. 68(6)). It stays nil "
        "until a user or dataset sets it. The model doesn't derive it from "
        "education_grants, which doesn't say what each grant pays for. It "
        "doesn't add to household income."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/70",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/61",
    )
