from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import IncomeTaxPrecision


class child_benefit_charge_income(IncomeTaxPrecision):
    value_type = float
    entity = Person
    label = "Income used for the High Income Child Benefit Charge"
    definition_period = YEAR
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/1/section/681C"

    def formula(person, period, parameters):
        return person("adjusted_net_income", period)
