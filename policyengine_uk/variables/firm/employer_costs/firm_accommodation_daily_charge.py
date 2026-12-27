from policyengine_uk.model_api import *


class firm_accommodation_daily_charge(Variable):
    value_type = float
    entity = Firm
    label = "Average daily accommodation charge"
    documentation = (
        "Average charge per day for the accommodation days in "
        "firm_accommodation_days_charged. The part above the daily accommodation "
        "offset reduces pay counted for the minimum wage. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/uksi/2015/621/regulation/16"
