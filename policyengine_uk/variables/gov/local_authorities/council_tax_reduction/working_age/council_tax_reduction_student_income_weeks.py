from policyengine_uk.model_api import *


class council_tax_reduction_student_income_weeks(Variable):
    value_type = float
    entity = Person
    label = "Weeks over which Council Tax Reduction spreads student income"
    documentation = (
        "The number of weeks over which a Council Tax Reduction scheme "
        "spreads a student's loan, or the grant of a student with no loan. "
        "Wales, Kingston upon Thames, Merton, Newham and Westminster, and "
        "Scotland before April 2022, use it for an applicant without "
        "Universal Credit. A loan is spread from September to the end of "
        "June, 42 or 43 weeks, in most years of a course of more than one "
        "year. In the final year and in a course of one year the weeks end "
        "with the course. In a course that starts in another season they "
        "leave out a quarter of the year. A grant is spread over the period "
        "of study, or the period for which it is paid. (WSI 2013/3029 Sch. "
        "11 paras. 4(5) and 9(2); SI 2012/2886 Sch. paras. 76 and 81; SSI "
        "2012/303 regs. 54 and 59.) While it is nil, the default, the model "
        "can't tell, and gives the reduction the household would have with "
        "no student income."
    )
    definition_period = YEAR
    reference = (
        "https://www.legislation.gov.uk/wsi/2013/3029/schedule/11",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/76",
        "https://www.legislation.gov.uk/uksi/2012/2886/schedule/paragraph/81",
        "https://www.legislation.gov.uk/ssi/2012/303/regulation/59/2022-03-31",
    )
