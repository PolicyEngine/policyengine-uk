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
        simulation = person.simulation
        rate = simulation.tax_benefit_system.get_variable("marginal_tax_rate")
        # A scenario can supply its own marginal rate for the cliff measure.
        if (
            rate.is_neutralized
            or simulation._get_recorded_input_array("marginal_tax_rate", period)
            is not None
        ):
            delta = parameters(period).gov.simulation.marginal_tax_rate_delta
            earnings = person("employment_income", period)
            pay_rise = increase_for_marginal_rate(earnings, delta) - earnings
            loss = (
                person("marginal_tax_rate", period).astype(np.float64) - 1
            ) * pay_rise
        else:
            loss = -person("household_net_income_change_from_pay_rise", period)
        return where(loss >= 0.005, loss, 0)
