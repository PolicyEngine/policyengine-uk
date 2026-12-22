from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rtfo_main_obligation_shortfall_litres(Variable):
    value_type = float
    entity = Firm
    label = "RTFO main obligation shortfall (litres)"
    documentation = (
        "Litres by which the renewable transport fuel the supplier evidences "
        "with RTF certificates (of any type) falls short of its main obligation "
        "for the obligation period (calendar year), by the specified date (15 "
        "September of the following year) (Renewable Transport Fuel Obligations "
        "Order 2007, SI 2007/3072, art 21(7) steps 1 and 2). The main "
        "obligation is 14.552% (2026) or 15.056% (2027) of the obligated amount "
        "(art 4(6C)). Supply the figure after certificates bought, carried over "
        "or redeemed; none of these is modelled. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
