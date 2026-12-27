from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_hdv_excess_co2_emissions(Variable):
    value_type = float
    entity = Firm
    label = "Heavy-duty vehicle excess CO2 emissions (gCO2/tkm)"
    documentation = (
        "A heavy-duty vehicle manufacturer's excess CO2 emissions for the "
        "reporting period, in grams of CO2 per tonne-km, calculated under Annex "
        "I point 6 of Regulation (EU) 2019/1242 as it stands in UK law "
        "(the excess over the target, or over the emission debt limit net of "
        "credits, summed over the new vehicles registered). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
