from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import measure_capital_gains_mtrs


class relative_capital_gains_retention_rate_change(Variable):
    value_type = float
    entity = Person
    label = "Log change in the capital gains retention rate"
    documentation = (
        "The log of the reform retention rate minus the log of the baseline "
        "retention rate. The model measures both marginal tax rates at the "
        "same gains before any realisation response. It subtracts each tax rate "
        "from one and floors each retained share at 0.001 before taking its "
        "logarithm. It returns zero when the simulation has no baseline or "
        "applies its baseline’s rules."
    )
    unit = "/1"
    definition_period = YEAR

    def formula(person, period, parameters):
        reform_mtr, baseline_mtr = measure_capital_gains_mtrs(person, period)

        # Floor the retention rate to keep the log defined where a marginal
        # pound of gains is taxed away in full.
        min_retention_rate = 0.001
        baseline_retention = np.maximum(1 - baseline_mtr, min_retention_rate)
        reform_retention = np.maximum(1 - reform_mtr, min_retention_rate)

        return np.log(reform_retention) - np.log(baseline_retention)
