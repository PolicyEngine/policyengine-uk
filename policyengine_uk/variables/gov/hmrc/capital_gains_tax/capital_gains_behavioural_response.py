from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import (
    badr_gains_before_response,
    realisation_factors,
)


class capital_gains_behavioural_response(Variable):
    value_type = float
    entity = Person
    label = "Capital gains behavioural response"
    documentation = (
        "Change in realised gains under a reform, using an elasticity with "
        "respect to the retention rate (1 by default) or the marginal tax rate. "
        "Under the retention-rate convention, gains eligible for Business Asset "
        "Disposal Relief or Investors’ Relief can use a separate elasticity. "
        "The marginal tax rate convention uses one elasticity for all gains. "
        "The response is zero with no baseline, matching baseline rules, the "
        "static setting, or when nobody has gains or losses before the response."
    )
    unit = GBP
    definition_period = YEAR

    def formula(person, period, parameters):
        factors = realisation_factors(person, period, parameters)
        if factors is None:
            return 0
        main_factor, _ = factors

        capital_gains = person("capital_gains_before_response", period)
        other_gains = capital_gains - badr_gains_before_response(person, period)
        return other_gains * (main_factor - 1) + person(
            "capital_gains_badr_behavioural_response", period
        )
