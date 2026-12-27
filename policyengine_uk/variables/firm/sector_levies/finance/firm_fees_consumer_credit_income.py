from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fees_consumer_credit_income(Variable):
    value_type = float
    entity = Firm
    label = "Annual income from credit-related regulated activities"
    documentation = (
        "Annual income from credit-related regulated activities, the tariff"
        " base of FCA fee blocks CC1 and CC2, FOS industry block 20, the "
        "money guidance levy and the illegal money lending levy, in pounds."
        " Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = (
        "https://handbook.fca.org.uk/handbook/fees4/fees4s20",
        "https://handbook.fca.org.uk/handbook/fees13/fees13s3",
    )
