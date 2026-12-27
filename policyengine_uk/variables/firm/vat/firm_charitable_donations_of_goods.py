from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_charitable_donations_of_goods(Variable):
    label = "Qualifying donations of goods to charity, for VAT"
    documentation = (
        "The value of standard-rated goods the firm gave free to charities "
        "in the year as qualifying charitable donations (VATA 1994 Sch 4 "
        "para 5A): for the charity's own non-business use or for it to give "
        "away, each item worth no more than £200 (household appliances, "
        "furniture, flooring, computers, mobile phones and tablets) or £100 "
        "(other goods), excluding tobacco, vaping products and dutiable "
        "alcohol. An item's value is the lower of its cost and the price, "
        "excluding VAT, of an identical or similar item (para 5A(3) to (5)). "
        "The per-item limits are not tested: supply only qualifying items. "
        "Used only for the memo line firm_vat_charitable_donations_relief. "
        "Defaults to 0; negative values are read as 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/1994/23/schedule/4/paragraph/5A"
