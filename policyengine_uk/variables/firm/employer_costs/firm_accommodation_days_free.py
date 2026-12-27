from policyengine_uk.model_api import *


class firm_accommodation_days_free(Variable):
    value_type = float
    entity = Firm
    label = "Worker days of free accommodation the firm provides"
    documentation = (
        "Days in the year, summed over the firm's minimum wage workers, on which the "
        "firm provides living accommodation for the whole day free of charge. The "
        "daily accommodation offset for each day counts as pay for the minimum wage "
        "(reg 16). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "day"
    reference = "https://www.legislation.gov.uk/uksi/2015/621/regulation/16"
