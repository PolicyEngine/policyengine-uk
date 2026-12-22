from policyengine_uk.model_api import *


class firm_domiciliary_patients_first_two(Variable):
    value_type = float
    entity = Firm
    label = "Domiciliary patients, first and second at an address"
    documentation = (
        "The number of domiciliary NHS sight test patients in the year who "
        "were the first or second seen at an address on a visit. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
