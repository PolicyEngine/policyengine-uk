from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_seafish_sea_fish_kg(Variable):
    value_type = float
    entity = Firm
    label = "Seafish levy: sea fish at the general rate (kg)"
    documentation = (
        "Kilograms of sea fish and shellfish bought first-hand at the general "
        "rate: whole or gutted white fish and other whole shellfish, and "
        "cockles, mussels or whelks without shell, in the model year. Defaults "
        "to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = (
        "https://www.legislation.gov.uk/uksi/1999/837/made",
        "https://seafish.org/about-us/the-seafish-levy/information-for-seafish-levy-payers",
    )
