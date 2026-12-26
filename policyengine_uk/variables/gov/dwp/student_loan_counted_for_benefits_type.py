from policyengine_uk.model_api import *


class StudentLoanType(Enum):
    MAINTENANCE = "Maintenance loan"
    MASTERS = "Postgraduate master's degree loan"
    DOCTORAL = "Postgraduate doctoral degree loan"


class student_loan_counted_for_benefits_type(Variable):
    value_type = Enum
    possible_values = StudentLoanType
    default_value = StudentLoanType.MAINTENANCE
    entity = Person
    label = "Kind of student loan that means tests count"
    documentation = (
        "The kind of loan in student_loan_counted_for_benefits. Universal "
        "Credit counts all three. Outside Universal Credit, Council Tax "
        "Reduction differs. From April 2022 Scotland's scheme counts a "
        "maintenance or master's loan and does not name a doctoral loan, so "
        "the model leaves one out there (SSI 2021/249 regs. 59 and 60). The schemes of Wales, Kingston upon "
        "Thames, Merton, Newham and Westminster, and Scotland's before April "
        "2022, name only loans towards a student's maintenance (WSI "
        "2013/3029 Sch. 11 para. 1; SI 2012/2886 Sch. Part 11; SSI 2012/303 "
        "reg. 52). For a loan they don't name, the model gives the reduction "
        "the household would have with no student income."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/59",
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/60",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/11/paragraph/1",
    )
