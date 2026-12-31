from policyengine_uk.model_api import *
from policyengine_uk.utils.statutory_parental_pay import received


class statutory_paternity_pay_received(Variable):
    value_type = float
    entity = Person
    label = "Statutory Paternity Pay received"
    documentation = (
        "The amount entered in statutory_paternity_pay for this person or, "
        "where that is nil, the amount worked out from the facts entered for "
        "them. In a household, earlier pay stops. In a dataset, it carries "
        "forward unless you enter "
        "zero or negative weeks or supply positive weeks, earnings, "
        "continuous employment and a qualifying year for pay from 2015-16. "
        "Income, tax, National Insurance and benefits read this."
    )
    definition_period = YEAR
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/1992/4/part/12ZA",)

    def formula(person, period, parameters):
        return received(person, "statutory_paternity_pay", period)
