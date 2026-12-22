from policyengine_uk.model_api import *


class firm_farm_disturbance_rent_received_additional(Variable):
    value_type = float
    entity = Firm
    label = "Yearly rent of holdings for which the firm received additional compensation in England and Wales"
    documentation = (
        "The yearly rent of agricultural holdings the firm left as tenant "
        "in the year, for which it received additional compensation in "
        "England and Wales. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
