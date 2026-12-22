from policyengine_uk.model_api import *


class firm_cir_group_ratio_debt_cap(Variable):
    value_type = float
    entity = Firm
    label = "Firm group ratio debt cap"
    documentation = (
        "The worldwide group's group ratio debt cap for the year: its "
        "qualifying net group-interest expense plus any excess debt cap "
        "generated in the previous period of account, under section 400(2) of "
        "TIOPA 2010. Used only where firm_cir_group_ratio_election is true. "
        "Amount supplied, including the excess debt cap carried forward. "
        "Defaults to 0, which gives a basic interest allowance of 0 under the "
        "group ratio method."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/section/400",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/414",
    )
