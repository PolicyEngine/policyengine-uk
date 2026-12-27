from policyengine_uk.model_api import *


class firm_pharmacy_first_consultations(Variable):
    value_type = float
    entity = Firm
    label = "Pharmacy First consultations"
    documentation = (
        "The number of Pharmacy First consultations the firm gave in the "
        "year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
