from policyengine_uk.model_api import *
from policyengine_uk.utils.child_benefit import charge_income


class child_benefit_charge_income(Variable):
    value_type = float
    entity = Person
    label = "Income the High Income Child Benefit Charge is based on"
    documentation = (
        "The person's own adjusted net income (ITEPA 2003 s. 681B). Under the "
        "joint reform, the total for the members it counts. The charge and the "
        "opt-out from payment both read this for the person who would be "
        "charged, so they always go by the same income."
    )
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681B"

    def formula(person, period, parameters):
        return charge_income(person, period, parameters)
