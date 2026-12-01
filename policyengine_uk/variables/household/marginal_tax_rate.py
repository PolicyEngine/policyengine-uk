from policyengine_uk.model_api import *
from policyengine_uk.utils.marginal_rates import increase_for_marginal_rate


class marginal_tax_rate(Variable):
    label = "Marginal tax rate"
    documentation = (
        "Percent of marginal income gains that do not increase household net "
        "income. The marginal income is gov.simulation.marginal_tax_rate_delta, "
        "or 0.1% of employment income where that is larger, and the rise in net "
        "income is divided by the rise in employment income as stored, so that "
        "float32 rounding stays negligible at any level of earnings."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        p = parameters(period).gov.simulation
        earnings = person("employment_income", period)
        pay_rise = (
            increase_for_marginal_rate(earnings, p.marginal_tax_rate_delta) - earnings
        )
        change = person("household_net_income_change_from_pay_rise", period)
        adult = person("adult_index", period)
        evaluated = (
            (adult >= 1) & (adult <= p.marginal_tax_rate_adults) & (pay_rise > 0)
        )
        return where(evaluated, 1 - change / where(evaluated, pay_rise, 1), 0)
