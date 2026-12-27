from policyengine_uk.model_api import *


class firm_cir_group_ratio_election(Variable):
    value_type = bool
    entity = Firm
    label = "Firm has made a group ratio election"
    documentation = (
        "Whether a group ratio election under paragraph 13 of Schedule 7A to "
        "TIOPA 2010 is in force for the year, so that the basic interest "
        "allowance uses the group ratio method (section 398) rather than the "
        "fixed ratio method (section 397). Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/8/schedule/7A/paragraph/13",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/396",
        "https://www.legislation.gov.uk/ukpga/2010/8/section/398",
    )
