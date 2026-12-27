from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_group_dst_online_marketplace_relevant_operating_expenses(Variable):
    value_type = float
    entity = Firm
    label = "Firm group online marketplaces expenses for the digital services tax alternative charge"
    documentation = (
        "Expenses of members of the firm's group, recognised in the "
        "accounting period, attributable (on a just and reasonable basis) "
        "to earning the UK revenues in "
        "firm_group_dst_online_marketplace_alternative_charge_revenues, other than "
        "interest, acquisition costs, expenses outside the normal course of "
        "business, changes in asset valuations and tax (Finance Act 2020 "
        "s.49). Read only where that category is elected. "
        "Before the cross-border relief disregard, which the model applies "
        "from firm_group_dst_cross_border_expenses. "
        "Supply the same group figure on every member's row. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/49"
