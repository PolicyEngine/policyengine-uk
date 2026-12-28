from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fsp_missed_soil_health_training(Variable):
    value_type = bool
    entity = Firm
    label = "Farm missed the Soil Nutrient Health Scheme training condition"
    documentation = (
        "Whether the farm had to complete Soil Nutrient Health Scheme "
        "training by 15 May 2027 to keep its full Farm Sustainability Payment "
        "(SR 2025/179 reg 3(1)) and did not. Read by "
        "firm_ni_farm_sustainability_payment_receipt. Defaults to false, a "
        "farm that met the condition."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = "https://www.legislation.gov.uk/nisr/2025/179/made"
