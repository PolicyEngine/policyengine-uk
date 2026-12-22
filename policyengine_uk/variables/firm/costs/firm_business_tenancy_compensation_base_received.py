from policyengine_uk.model_api import *


class firm_business_tenancy_compensation_base_received(Variable):
    value_type = float
    entity = Firm
    label = "Rateable value of holdings for which the firm received compensation, under 14 years"
    documentation = (
        "The rateable value of business holdings in England and Wales the "
        "firm left as tenant in the year, receiving compensation for a "
        "refused new tenancy, where it occupied them for under 14 years. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
