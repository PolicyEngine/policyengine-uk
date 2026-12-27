from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rtfo_development_fuel_shortfall_litres(Variable):
    value_type = float
    entity = Firm
    label = "RTFO development fuel target shortfall (litres)"
    documentation = (
        "Litres by which the development fuel the supplier evidences with "
        "development fuel RTF certificates falls short of its development fuel "
        "target for the obligation period (SI 2007/3072 art 21(7) steps 1 and "
        "2). The target is 1.863% (2026) or 2.109% (2027) of the obligated "
        "amount (art 4(6C)). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
