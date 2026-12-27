from policyengine_uk.model_api import *


class firm_business_tenancy_compensation_base_received_14_years(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of holdings for which the firm received compensation, 14 years or more"
    documentation = (
        "As firm_business_tenancy_compensation_base_received, where the "
        "firm's business occupied the holding for the last 14 years. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
