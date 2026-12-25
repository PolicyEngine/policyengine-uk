from policyengine_uk.model_api import *


class statutory_paternity_pay_received(Variable):
    value_type = float
    entity = Person
    label = "Statutory Paternity Pay received"
    documentation = (
        "The amount entered in statutory_paternity_pay for this person or, "
        "where that is nil, the amount worked out from the facts entered for "
        "them. Income, tax, National Insurance and benefits read this."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/part/12ZA",)

    def formula(person, period, parameters):
        entered = person("statutory_paternity_pay", period)
        return where(
            entered != 0, entered, person("statutory_paternity_pay_calculated", period)
        )
