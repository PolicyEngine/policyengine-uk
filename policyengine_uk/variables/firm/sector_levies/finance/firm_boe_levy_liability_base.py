from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_boe_levy_liability_base(Variable):
    value_type = float
    entity = Firm
    label = "Average liability base for the Bank of England levy"
    documentation = (
        "The firm's average liability base for the reference period of the "
        "levy year: the average of its sterling and foreign currency "
        "eligible liabilities over 1 October to 31 December of the year "
        "before the levy year starts (SI 2024/252 reg 3(5) and reg 4). "
        "Model year Y is the levy year starting 1 March Y. Only eligible "
        "institutions (banks and building societies) have one. Defaults to "
        "0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2024/252/regulation/3",)
