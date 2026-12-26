from policyengine_uk.model_api import *


class files_tax_return(Variable):
    value_type = bool
    entity = Person
    label = "Files a Self Assessment tax return"
    documentation = (
        "Answer yes for a person who sends HMRC a Self Assessment tax return for the "
        "year, whatever the reason. Any student loan repayment is then worked out on "
        "their total income too, and not on their pay alone. It needs no entry for "
        "someone whom the model's own test takes to file "
        "(student_loan_repaid_through_tax_return), and an answer of no doesn't "
        "overrule that test. An entry changes nothing for other people, and carries "
        "over to later years until another is entered. Only student loan repayments "
        "and Plan 2 interest read it."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1970/9/section/8"
