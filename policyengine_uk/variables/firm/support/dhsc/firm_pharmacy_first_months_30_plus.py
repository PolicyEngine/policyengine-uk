from policyengine_uk.model_api import *


class firm_pharmacy_first_months_30_plus(Variable):
    value_type = float
    entity = Firm
    label = "Months with 30 or more Pharmacy First pathway consultations"
    documentation = (
        "The number of months in the year in which the firm gave 30 or more "
        "Pharmacy First clinical pathway consultations. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
