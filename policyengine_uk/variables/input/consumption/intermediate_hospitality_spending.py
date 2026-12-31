from policyengine_uk.model_api import *


class intermediate_hospitality_spending(Variable):
    label = "Actual qualifying spending at 12.5% excluding VAT"
    documentation = (
        "Of the two qualifying annual amounts combined, how much fell from "
        "1 October 2021 to 31 March 2022? Capped at the combined total. "
        "Leave unset (-1) to spread remaining spending evenly."
    )
    entity = Household
    value_type = float
    default_value = -1
    definition_period = YEAR
    unit = GBP
    quantity_type = FLOW
    reference = "https://www.legislation.gov.uk/ukpga/2021/26/section/93"
