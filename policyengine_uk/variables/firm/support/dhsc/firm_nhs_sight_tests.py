from policyengine_uk.model_api import *


class firm_nhs_sight_tests(Variable):
    value_type = float
    entity = Firm
    label = "NHS sight tests"
    documentation = (
        "The number of NHS sight tests the firm gave in England in the "
        "year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
