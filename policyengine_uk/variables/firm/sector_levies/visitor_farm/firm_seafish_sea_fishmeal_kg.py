from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_seafish_sea_fishmeal_kg(Variable):
    value_type = float
    entity = Firm
    label = "Seafish levy: sea fishmeal (kg)"
    documentation = (
        "Kilograms of sea fishmeal bought first-hand (including imported "
        "fishmeal), in the model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1999/837/made",
        "https://seafish.org/about-us/the-seafish-levy/information-for-seafish-levy-payers",
    )
