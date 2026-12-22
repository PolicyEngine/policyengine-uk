from policyengine_uk.model_api import *


class firm_pharmacy_emergency_contraception_consultations(Variable):
    value_type = float
    entity = Firm
    label = "Emergency hormonal contraception consultations"
    documentation = (
        "The number of emergency hormonal contraception consultations the "
        "firm gave in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
