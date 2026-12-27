from policyengine_uk.model_api import *


class firm_accommodation_days_charged(Variable):
    value_type = float
    entity = Firm
    label = "Worker days of accommodation the firm charges for"
    documentation = (
        "Days in the year, summed over the firm's minimum wage workers, on which the "
        "firm provides living accommodation for the whole day and charges for it "
        "(National Minimum Wage Regulations 2015 reg 16). Used by the memo "
        "firm_accommodation_offset_adjustment. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "day"
    reference = "https://www.legislation.gov.uk/uksi/2015/621/regulation/16"
