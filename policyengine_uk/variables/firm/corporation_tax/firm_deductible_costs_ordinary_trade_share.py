from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_deductible_costs_ordinary_trade_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of a firm's deductible costs attributed to its ordinary trade"
    documentation = (
        "The share of the firm's deductible modelled costs that falls on its "
        "ordinary trade, the profits in firm_profits_before_patent_box, as "
        "opposed to tonnage tax activities or a ring fence trade. With the "
        "corporation tax feedback on, only this share of the cost change "
        "comes off ordinary profits: in law a cost of the tonnage tax "
        "activities gives no relief, and a cost of the ring fence trade "
        "reduces ring fence profits, which the feedback does not reach. "
        "Values are held between 0 and 1. The default of 1 attributes every "
        "cost to the ordinary trade."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 1
    reference = (
        "https://www.legislation.gov.uk/ukpga/2009/4/section/54",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/22/paragraph/55",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/279",
    )
