from policyengine_uk.model_api import *


class firm_smart_plus_milestones(Variable):
    value_type = float
    entity = Firm
    label = "SMarT Plus milestones"
    documentation = (
        "The SMarT Plus junior officer milestones the firm's sponsored "
        "officers reached in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers"
