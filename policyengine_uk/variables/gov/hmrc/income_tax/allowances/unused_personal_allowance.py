from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import investment_gift_relief


class unused_personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Unused personal allowance"
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        income = person("net_income", period)
        gifts = investment_gift_relief(person, period, parameters, income)
        return max_(person("personal_allowance", period) - (income - gifts), 0)
