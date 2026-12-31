from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import received


class statutory_maternity_pay_received(Variable):
    value_type = float
    entity = Person
    label = "Statutory Maternity Pay received"
    documentation = (
        "The amount entered in statutory_maternity_pay for this person or, "
        "where that is nil, the amount worked out from the facts entered for "
        "them. In a household, earlier pay stops. In a dataset, it carries "
        "forward until both numbers "
        "of weeks are entered for this year: two zeros for no leave or, for pay "
        "from 2015-16, the weeks with earnings, continuous employment and a "
        "qualifying year. "
        "A positive Maternity Allowance also preserves carried pay, unless both "
        "numbers are zero. "
        "Income, tax, National Insurance and benefits read this."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/part/XII",)

    def formula(person, period, parameters):
        return received(person, "statutory_maternity_pay", period)
