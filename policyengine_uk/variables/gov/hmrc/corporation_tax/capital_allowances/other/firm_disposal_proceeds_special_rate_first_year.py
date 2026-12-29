from policyengine_uk.model_api import *


class firm_disposal_proceeds_special_rate_first_year(Variable):
    value_type = float
    entity = Firm
    label = "Firm disposal value of special rate plant that had the 50% first-year allowance"
    documentation = (
        "Disposal value brought into account in the year for special rate "
        "plant and machinery whose whole cost had the 50% first-year "
        "allowance: the SR allowance on spend from April 2021 to March 2023 "
        "(Finance Act 2021) or the section 45S allowance from April 2023. "
        "Where only part of the cost had it, enter the disposal value times "
        "that part. Not part of any other disposal input. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/59B",
        "https://www.legislation.gov.uk/ukpga/2021/26/section/13",
    )
