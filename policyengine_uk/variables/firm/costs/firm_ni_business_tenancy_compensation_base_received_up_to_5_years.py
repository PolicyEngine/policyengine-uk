from policyengine_uk.model_api import *


class firm_ni_business_tenancy_compensation_base_received_up_to_5_years(Variable):
    value_type = float
    entity = Firm
    label = "Net annual value of Northern Ireland holdings for which the firm received compensation, up to 5 years"
    documentation = (
        "The net annual value of Northern Ireland business holdings the "
        "firm left as tenant in the year, receiving compensation, where the "
        "qualifying period was up to 5 years. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
