from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import (
    badr_gains_before_response,
    realisation_factors,
)


class capital_gains_badr_behavioural_response(Variable):
    value_type = float
    entity = Person
    label = "Behavioural response of Business Asset Disposal Relief or Investors’ Relief gains"
    documentation = (
        "The part of the total realisation response due to gains eligible for "
        "Business Asset Disposal Relief or Investors’ Relief. It applies to "
        "positive relief gains up to the person’s positive total gains before "
        "the response. The retention-rate convention uses "
        "capital_gains_badr_elasticity. The marginal tax rate convention uses "
        "the same elasticity as for other gains."
    )
    unit = GBP
    definition_period = YEAR

    def formula(person, period, parameters):
        factors = realisation_factors(person, period, parameters)
        if factors is None:
            return 0
        _, badr_factor = factors
        return badr_gains_before_response(person, period) * (badr_factor - 1)
