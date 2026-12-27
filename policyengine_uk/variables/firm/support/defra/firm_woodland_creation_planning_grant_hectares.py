from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_woodland_creation_planning_grant_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Woodland Creation Planning Grant paid area in the year"
    documentation = (
        "Paid area, in hectares, of the woodland creation plan for which the "
        "Forestry Commission paid the firm a Woodland Creation Planning Grant "
        "in the year: the net planting area plus open space up to 20% of the "
        "gross area, in England. Taken as one project whose Stage 1 and "
        "Stage 2 are both paid in the year. Read by "
        "firm_woodland_creation_planning_grant_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "hectare"
    reference = "https://www.gov.uk/guidance/woodland-creation-planning-grant"
