from policyengine_uk.model_api import *


class firm_smart_cadet_weeks_years_2_and_3(Variable):
    value_type = float
    entity = Firm
    label = "SMarT cadet weeks in years 2 and 3"
    documentation = (
        "The weekly SMarT instalments for officer cadets in their second "
        "and third years the firm sponsored that fell in the year. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.gov.uk/government/publications/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers/min-678-m-enhancement-to-the-current-support-for-maritime-training-smart-fund-and-additional-support-for-junior-officers"
