from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_group_dst_alternative_charge_revenues(Variable):
    value_type = float
    entity = Firm
    label = "Firm group UK digital services revenues under the alternative charge"
    documentation = (
        "UK digital services revenues of the firm's group in the categories "
        "(social media service, internet search engine, online marketplace) "
        "for which the group elects the alternative basis of charge for the "
        "accounting period (Finance Act 2020 s.48(1) to (3)), before the "
        "cross-border relief disregard, which the model applies. Supply the "
        "same group figure on every member's row. Cross-border marketplace "
        "revenues (firm_group_dst_cross_border_revenues) are taken to be "
        "among these revenues as far as they go, so where the group claims "
        "that relief and elects for some categories but not the online "
        "marketplace, supply these revenues already net of the 50% "
        "disregard and leave the cross-border inputs unset. With several "
        "categories elected, the model uses one operating margin for them "
        "all, which is exact only where the margins are equal. Positive "
        "values mean the election is made. Defaults to 0: no election."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2020/14/section/48"
