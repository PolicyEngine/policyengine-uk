from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import capital_gains_response_assumption


class capital_gains_elasticity(Variable):
    value_type = float
    entity = Person
    label = "Elasticity of capital gains realisations"
    documentation = (
        "Elasticity of realisations with respect to the capital gains retention "
        "rate for gains outside the combined Business Asset Disposal Relief and "
        "Investors’ Relief component. It reads "
        "gov.simulation.capital_gains_responses.elasticity and is zero when the "
        "marginal tax rate convention applies."
    )
    unit = "/1"
    definition_period = YEAR

    def formula(person, period, parameters):
        return capital_gains_response_assumption(person.simulation, period).elasticity
