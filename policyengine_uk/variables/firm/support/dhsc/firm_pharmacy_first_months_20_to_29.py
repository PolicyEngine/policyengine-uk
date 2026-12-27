from policyengine_uk.model_api import *


class firm_pharmacy_first_months_20_to_29(Variable):
    value_type = float
    entity = Firm
    label = "Months with 20 to 29 Pharmacy First pathway consultations"
    documentation = (
        "The number of months in the year in which the firm gave 20 to 29 "
        "Pharmacy First clinical pathway consultations. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
