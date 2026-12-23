from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ahdb_milk_litres(Variable):
    value_type = float
    entity = Firm
    label = "AHDB levy: litres of milk"
    documentation = (
        "Litres of milk the firm buys from producers, or sells as a direct "
        "seller, in Great Britain (the milk levy is payable by the buyer or the "
        "direct seller, Sch 3 para 21(1)) in the model year. Defaults to 0."
    )
    definition_period = YEAR
    default_value = 0
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/uksi/2008/576/schedule/3/part/5",)
