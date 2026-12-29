from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_group_dst_online_marketplace_alternative_charge_revenues(Variable):
    value_type = float
    entity = Firm
    label = "Firm group UK online marketplaces revenues under the digital services tax alternative charge"
    documentation = (
        "UK digital services revenues of the firm's group from online marketplaces, "
        "where the group elects the alternative basis of charge for that "
        "category for the accounting period (Finance Act 2020 s.48(1) to "
        "(3)). Leave 0 if the category is not elected: its revenues are "
        "then charged at the ordinary rate as part of the group's UK "
        "digital services revenues. "
        "Before the cross-border relief disregard, which the model applies "
        "from firm_group_dst_cross_border_revenues. "
        "Supply the same group figure on every member's row. Defaults to "
        "0: no election."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/48"
