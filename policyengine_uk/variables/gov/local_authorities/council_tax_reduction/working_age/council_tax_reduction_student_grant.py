from policyengine_uk.model_api import *


class council_tax_reduction_student_grant(Variable):
    value_type = float
    entity = Person
    label = "Student grant that Council Tax Reduction counts itself"
    documentation = (
        "The grant for a course year that a Council Tax Reduction scheme "
        "counts for a student with no student loan, where the applicant has "
        "no award of Universal Credit. Enter it before the £303 for travel "
        "and £390 for books and equipment. It can differ from the grant that "
        "Universal Credit counts (student_grant_counted_for_benefits). From "
        "April 2022 Scotland leaves out what is meant for another person or "
        "a home kept elsewhere, such as a nursing student's allowance for "
        "dependants (SSI 2021/249 reg. 61(d) and (e)). Wales leaves out the "
        "parents' learning allowance and care leavers' bursaries (WSI "
        "2013/3029 Sch. 11 para. 4). While it is nil, the default, the model "
        "can't tell what the scheme counts, and gives the reduction the "
        "household would have with no student income."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2021/249/regulation/61",
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/11/paragraph/4",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/76",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/54/2022-03-31",
    )
