from policyengine_uk.model_api import *


class firm_disposal_proceeds_super_deduction(Variable):
    value_type = float
    entity = Firm
    label = "Firm disposal value of plant that had the super-deduction"
    documentation = (
        "Disposal value brought into account in the year for plant and "
        "machinery whose cost had the 130% super-deduction (spend from April "
        "2021 to March 2023, Finance Act 2021), times the share of its "
        "cost that had it (s.12(4)). Not part of firm_disposal_proceeds_main_pool "
        "or any other disposal input. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2021/26/section/12"
