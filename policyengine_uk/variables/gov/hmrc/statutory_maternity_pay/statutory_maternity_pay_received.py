from policyengine_uk.model_api import *


class statutory_maternity_pay_received(Variable):
    value_type = float
    entity = Person
    label = "Statutory Maternity Pay received"
    documentation = (
        "The amount entered in statutory_maternity_pay for this person or, "
        "where that is nil, the amount worked out from the facts entered for "
        "them. Income, tax, National Insurance and benefits read this."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/part/XII",)

    def formula(person, period, parameters):
        entered = person("statutory_maternity_pay", period)
        return where(
            entered != 0, entered, person("statutory_maternity_pay_calculated", period)
        )
