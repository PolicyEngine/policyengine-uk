from policyengine_uk.model_api import *
from policyengine_core.simulations import *
from policyengine_uk.utils.capital_gains import capital_gains_response_assumption


class capital_gains_badr_elasticity(Variable):
    value_type = float
    entity = Person
    label = "Realisation elasticity for Business Asset Disposal Relief or Investors’ Relief gains"
    documentation = (
        "Elasticity of realisations with respect to the capital gains retention "
        "rate for the combined Business Asset Disposal Relief and Investors’ "
        "Relief component. It uses the main elasticity by default and "
        "gov.simulation.capital_gains_responses.badr_elasticity when the "
        "simulation enables separate_badr_elasticity. It is zero when the marginal tax "
        "rate convention applies."
    )
    unit = "/1"
    definition_period = YEAR

    def formula(person, period, parameters):
        assumption = capital_gains_response_assumption(person.simulation, period)
        return where(
            assumption.separate_badr_elasticity,
            assumption.badr_elasticity,
            person("capital_gains_elasticity", period),
        )
