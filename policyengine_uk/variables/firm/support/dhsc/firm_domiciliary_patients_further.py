from policyengine_uk.model_api import *


class firm_domiciliary_patients_further(Variable):
    value_type = float
    entity = Firm
    label = "Domiciliary patients, third and later at an address"
    documentation = (
        "The number of domiciliary NHS sight test patients in the year who "
        "were the third or later seen at an address on a visit. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
