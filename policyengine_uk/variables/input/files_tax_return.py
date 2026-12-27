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
        "overrule that test. Without an entry the model takes anyone else not to "
        "file, as most people who pay Income Tax don't. If they do file, for a "
        "reason that the model can't see, their repayment can be too low without "
        "it. An entry changes nothing for other people, and each tax "
        "year needs its own: an entry for one year doesn't stand in another. Only "
        "student loan repayments and Plan 2 interest read it."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.legislation.gov.uk/ukpga/1970/9/section/8"

    def formula(person, period, parameters):
        # A return is for one tax year, so an entry must not carry over to the next.
        return person.filled_array(False)
