from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fruit_vegetable_marketed_production_value(Variable):
    value_type = float
    entity = Firm
    label = (
        "Value of marketed production of a fruit and vegetable producer organisation"
    )
    documentation = (
        "The value of marketed production of a recognised fruit and vegetable "
        "producer organisation, the base of the aid ceiling in Regulation "
        "(EU) No 1308/2013 art. 34. In Scotland, from 30 January 2026, only "
        "produce grown in Scotland counts. Read by "
        "firm_england_fruit_vegetable_aid_receipt, "
        "firm_scotland_fruit_vegetable_aid_receipt and "
        "firm_ni_fruit_vegetable_aid_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/eur/2013/1308/article/34"
