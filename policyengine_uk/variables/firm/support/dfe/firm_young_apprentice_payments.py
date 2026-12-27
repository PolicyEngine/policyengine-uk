from policyengine_uk.model_api import *


class firm_young_apprentice_payments(Variable):
    value_type = float
    entity = Firm
    label = "Payments for young apprentices received"
    documentation = (
        "The number of £1,000 employer payments for young apprentices (aged "
        "16 to 18, or 19 to 24 and a care leaver or with an education, "
        "health and care plan) the firm received in the year in England. "
        "Count a part payment as its share of £1,000. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
