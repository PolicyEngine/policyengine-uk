from policyengine_uk.model_api import *


class firm_smart_cadet_weeks_year_1(Variable):
    value_type = float
    entity = Firm
    label = "SMarT cadet weeks in year 1"
    documentation = (
        "The weekly SMarT instalments for first-year officer cadets the "
        "firm sponsored that fell in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers"
