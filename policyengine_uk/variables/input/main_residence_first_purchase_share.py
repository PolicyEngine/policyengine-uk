from policyengine_uk.model_api import *


class main_residence_first_purchase_share(Variable):
    label = "First-time buyer share of main residence purchases"
    documentation = (
        "The share, from 0 to 1, of the household's possible main residence "
        "purchases this year that would be first purchases. The dataset "
        "supplies this share. It defaults to 0 and is not uprated."
    )
    entity = Household
    definition_period = YEAR
    value_type = float
    unit = "/1"
    default_value = 0
