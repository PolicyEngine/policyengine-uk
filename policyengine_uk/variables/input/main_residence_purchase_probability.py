from policyengine_uk.model_api import *


class main_residence_purchase_probability(Variable):
    label = "Annual probability of buying the main residence"
    documentation = (
        "The probability, from 0 to 1, that an owner household buys its "
        "main residence during the year. The dataset supplies this probability. "
        "It defaults to 0 and is not uprated."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    default_value = 0
