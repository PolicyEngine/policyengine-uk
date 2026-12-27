from policyengine_uk.model_api import *


class firm_apprenticeship_hiring_payments(Variable):
    value_type = float
    entity = Firm
    label = "Apprenticeship hiring payments received"
    documentation = (
        "The number of £2,000 apprenticeship hiring payments the firm "
        "received in the year, for apprentices aged 16 to 24 starting from "
        "1 October 2026 in England. The payment comes in two equal parts: "
        "count each part received as 0.5. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
