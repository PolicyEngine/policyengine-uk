from policyengine_uk.model_api import *


class firm_farm_disturbance_rent_received_additional_scotland(Variable):
    value_type = float
    entity = Firm
    label = "Yearly rent of holdings for which the firm received the additional payment in Scotland"
    documentation = (
        "The yearly rent of agricultural holdings the firm left as tenant "
        "in the year, for which it received the additional payment in "
        "Scotland. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
