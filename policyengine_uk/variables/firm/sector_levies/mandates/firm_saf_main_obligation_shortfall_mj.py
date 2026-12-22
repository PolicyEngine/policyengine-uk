from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_saf_main_obligation_shortfall_mj(Variable):
    value_type = float
    entity = Firm
    label = "SAF mandate main obligation shortfall (MJ)"
    documentation = (
        "Megajoules by which the sustainable aviation fuel the supplier "
        "evidences with SAF certificates falls short of its main obligation for "
        "the obligation period (calendar year) by the specified date, 15 "
        "September of the following year (Renewable Transport Fuel Obligations "
        "(Sustainable Aviation Fuel) Order 2024, SI 2024/1187, art 21(9),(10)). "
        "The main obligation is 3.734% (2026), 5.485% (2027) or 7.082% (2028) "
        "of the energy content of the obligated amount (art 3(7)). Supply the "
        "figure after certificates bought or carried over; none of this is "
        "modelled. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
