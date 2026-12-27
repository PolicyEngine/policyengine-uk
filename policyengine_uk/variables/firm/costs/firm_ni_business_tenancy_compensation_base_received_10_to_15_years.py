from policyengine_uk.model_api import *


class firm_ni_business_tenancy_compensation_base_received_10_to_15_years(Variable):
    value_type = float
    entity = Firm
    label = "Net annual value of Northern Ireland holdings for which the firm received compensation, over 10 and up to 15 years"
    documentation = (
        "The net annual value of Northern Ireland business holdings the "
        "firm left as tenant in the year, receiving compensation, where the "
        "qualifying period was over 10 and up to 15 years. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
