from policyengine_uk.model_api import *
from policyengine_uk.utils.marginal_rates import increase_for_marginal_rate


class cliff_gap(Variable):
    value_type = float
    entity = Person
    label = "cliff gap"
    unit = GBP
    documentation = (
        "Household net income lost when this person's earnings rise. Treat a "
        "loss smaller than half a penny as zero."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        delta = parameters(period).gov.simulation.marginal_tax_rate_delta
        earnings = person("employment_income", period)
        pay_rise = increase_for_marginal_rate(earnings, delta) - earnings
        mtr = person("marginal_tax_rate", period)
        loss = (mtr - 1) * pay_rise
        # Discard sub-penny noise from float32 household net income.
        return where(loss >= 0.005, loss, 0)
