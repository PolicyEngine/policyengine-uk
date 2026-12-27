from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_seafish_pelagic_fish_kg(Variable):
    value_type = float
    entity = Firm
    label = "Seafish levy: pelagic fish (kg)"
    documentation = (
        "Kilograms of whole or gutted pelagic fish bought first-hand or "
        "trans-shipped within British fishery limits, in the model year. "
        "Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1999/837/made",
        "https://seafish.org/about-us/the-seafish-levy/information-for-seafish-levy-payers",
    )
