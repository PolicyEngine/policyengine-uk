from policyengine_uk.model_api import *
from policyengine_uk.utils.income_tax import investment_gift_relief, supplied_tax_input


class unused_personal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Unused personal allowance"
    definition_period = YEAR
    unit = GBP

    def formula(person, period, parameters):
        income = person("net_income", period)
        # Supplied ANI only restores relief backed by independent income.
        supplied = supplied_tax_input(person, "adjusted_net_income", period)
        relief = investment_gift_relief(
            person, period, parameters, income if supplied is None else None
        )
        return max_(0, person("personal_allowance", period) - (income - relief))
