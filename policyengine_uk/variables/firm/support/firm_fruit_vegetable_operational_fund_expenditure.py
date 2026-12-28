from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fruit_vegetable_operational_fund_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Fruit and vegetable operational programme expenditure"
    documentation = (
        "Expenditure a recognised fruit and vegetable producer organisation "
        "actually incurs in the scheme year under its approved operational "
        "programme (Regulation (EU) No 1308/2013 art. 34 as it applies in "
        "Scotland and in Northern Ireland, and in England until 31 December "
        "2025). Read by firm_england_fruit_vegetable_aid_receipt, "
        "firm_scotland_fruit_vegetable_aid_receipt and "
        "firm_ni_fruit_vegetable_aid_receipt, each for a firm in its own "
        "nation (firm_region). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/eur/2013/1308/article/34"
