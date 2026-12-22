from policyengine_uk.model_api import *


class firm_foundation_apprentice_day_242_payments(Variable):
    value_type = float
    entity = Firm
    label = "Foundation apprenticeship payments at day 242"
    documentation = (
        "The number of foundation apprentices for whom the firm received "
        "the day 242 payment in the year (England). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
