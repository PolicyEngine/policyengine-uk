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
        "2013 regs. 68(5) and 69). For qualifying postgraduate loans enter "
        "30% of the maximum (reg. 69(1A)). In Great Britain (England, Wales "
        "and Scotland), from 4 August 2016 to 14 July 2020 this covers only "
        "master's loans under the Education (Postgraduate Master’s Degree "
        "Loans) Regulations 2016. From 15 July 2020 in Great Britain and "
        "Northern Ireland it covers master's and doctoral loans under section "
        "22 of the Teaching and Higher Education Act 1998. Enter zero under "
        "this provision before the relevant start date. Check the loan scheme, "
        "as the student's nation alone does not establish coverage. Apply the "
        "maintenance rule separately to qualifying maintenance loans. Leave out tuition fee "
        "loans and special support loans, which are not for maintenance (reg. "
        "68(7); DWP Advice for Decision Making H6006 and H6131). Until 31 "
        "March 2024 a young student's bursary paid in Scotland under "
        "regulation 4(1)(c) of the Students' Allowances (Scotland) Regulations "
        "2007 counts as a student loan (reg. 68(7) as it then stood), so add "
        "it to the loan here. From 1 April 2024 in Great Britain, and 3 April "
        "2024 in Northern Ireland, Universal Credit treats it as a grant: "
        "leave it out for a student with a loan. Council Tax Reduction in "
        "Scotland still counts it with the loan (SSI 2021/249 reg. 4(1)), as "
        "do Wales (WSI 2013/3029 Sch. 11 para. 1) and England's default "
        "scheme (SI 2012/2886) for an applicant without Universal Credit, so "
        "from April 2024 the model counts too little there. Scotland's "
        "Council Tax Reduction rules don't name a doctoral loan (SSI 2021/249 "
        "regs. 59 and 60), so the model counts too much there for a student "
        "with one. It stays "
        "nil until a user or dataset sets it. The model doesn't derive it "
        "from student_loans, which doesn't say what the loan is for or how "
        "much the student could have borrowed. It doesn't add to household "
        "income."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/68/2024-03-31",
        "https://www.legislation.gov.uk/uksi/2024/341/regulation/7",
        "https://www.legislation.gov.uk/uksi/2013/376/regulation/69",
        "https://www.legislation.gov.uk/uksi/2016/743/regulation/6",
        "https://www.legislation.gov.uk/uksi/2020/618/regulation/8",
        "https://www.legislation.gov.uk/nisr/2020/108/regulation/8",
        "https://www.gov.uk/government/publications/advice-for-decision-making-staff-guide",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/4",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/59",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/60",
    )
