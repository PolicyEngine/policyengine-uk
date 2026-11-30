from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import measure_capital_gains_mtrs


class relative_capital_gains_mtr_change(Variable):
    value_type = float
    entity = Person
    label = "Log change in the marginal tax rate on capital gains"
    documentation = (
        "The log of the reform marginal tax rate minus the log of the baseline "
        "rate, for the marginal tax rate convention. The model measures both "
        "rates at the same gains before any realisation response and floors "
        "each rate at 0.001 before taking its logarithm. It returns zero when "
        "the simulation has no baseline or applies its baseline’s rules."
    )
    unit = "/1"
    definition_period = YEAR

    def formula(person, period, parameters):
        reform_mtr, baseline_mtr = measure_capital_gains_mtrs(person, period)

        # Floor both rates so their logarithms are defined.
        min_rate = 0.001
        baseline_mtr_adj = np.maximum(baseline_mtr, min_rate)
        reform_mtr_adj = np.maximum(reform_mtr, min_rate)

        return np.log(reform_mtr_adj) - np.log(baseline_mtr_adj)
