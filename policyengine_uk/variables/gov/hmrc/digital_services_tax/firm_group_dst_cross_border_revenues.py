from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_group_dst_cross_border_revenues(Variable):
    value_type = float
    entity = Firm
    label = "Firm group UK digital services revenues from cross-border marketplace transactions"
    documentation = (
        "UK digital services revenues of the firm's group from relevant "
        "cross-border transactions, where the group claims the relief in "
        "its DST return (Finance Act 2020 s.50): transactions on an online "
        "marketplace the group provides, with a user normally in or "
        "established in another territory, whose revenues are subject to a "
        "digital services tax there. Half of them is disregarded in the "
        "group's total UK digital services revenues (s.50(2)), but not in "
        "the threshold test of s.46. The disregard falls on the online "
        "marketplace revenues, whether or not that category is elected for "
        "the alternative charge. Supply the same group figure on every "
        "member's row. Defaults to 0: no claim."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/50"
