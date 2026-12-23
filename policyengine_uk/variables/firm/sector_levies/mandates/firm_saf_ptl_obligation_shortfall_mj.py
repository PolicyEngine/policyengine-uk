from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_saf_ptl_obligation_shortfall_mj(Variable):
    value_type = float
    entity = Firm
    label = "SAF mandate power-to-liquid obligation shortfall (MJ)"
    documentation = (
        "Megajoules by which the power-to-liquid aviation fuel the supplier "
        "evidences with SAF certificates falls short of its power-to-liquid "
        "obligation for the obligation period (SI 2024/1187 art 21(9),(10)). "
        "The obligation is 0% until 2027 and 0.215% in 2028 (art 3(7)), so the "
        "shortfall is 0 before 2028. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
