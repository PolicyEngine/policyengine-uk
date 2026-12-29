from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_group_dst_cross_border_expenses(Variable):
    value_type = float
    entity = Firm
    label = "Firm group relevant operating expenses from cross-border marketplace transactions"
    documentation = (
        "The part of "
        "firm_group_dst_online_marketplace_relevant_operating_expenses that "
        "results from relevant cross-border transactions, where the group "
        "claims the relief (Finance Act 2020 s.50(3)): half of it is "
        "disregarded in the operating margin. Not read unless the online "
        "marketplace is elected for the alternative charge. Supply the same group figure on every member's "
        "row. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/50"
