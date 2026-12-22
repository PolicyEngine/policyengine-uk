from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_green_plant_exempt_rateable_value(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of exempt green plant and machinery"
    documentation = (
        "Rateable value that the firm's renewable generation or storage "
        "plant, or the storage and transmission plant of its electric "
        "vehicle charging points, would add in England without the "
        "exemption in SI 2022/405. That value is already left out of "
        "firm_rateable_value, which keeps its meaning; this input only "
        "feeds the memo firm_green_plant_rates_exemption. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/uksi/2022/405/made"
