from policyengine_uk.model_api import *


class student_loan_counted_for_benefits(Variable):
    value_type = float
    entity = Person
    label = "Student loan for a course year that means tests count"
    documentation = (
        "The loan for one course year that Universal Credit counts as student "
        "income, before any disregard. For a maintenance loan, enter the most "
        "the student could borrow by taking reasonable steps, even if they "
        "borrow less or nothing, and before any reduction for their own or "
        "their family's means or for a grant (Universal Credit Regulations "
        "2013 regs. 68(5) and 69). For a postgraduate master's or doctoral "
        "loan, enter 30% of that maximum (reg. 69(1A)). Leave out tuition fee "
        "loans and special support loans, which are not for maintenance (reg. "
        "68(7); DWP Advice for Decision Making H6006 and H6131). Council Tax "
        "Reduction in Oxford counts the same amount. So does Scotland's, but "
        "its rules don't name a doctoral loan (SSI 2021/249 regs. 59 and 60), "
        "so the model counts too much there for a student with one. It stays "
        "nil until a user or dataset sets it. The model doesn't derive it "
        "from student_loans, which doesn't say what the loan is for or how "
        "much the student could have borrowed. It doesn't add to household "
        "income."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/69",
        "https://www.gov.uk/government/publications/advice-for-decision-making-staff-guide",
        "https://www.oxford.gov.uk/council-tax-reduction/council-tax-reduction-scheme-2026-27/3",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/59",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/60",
    )
