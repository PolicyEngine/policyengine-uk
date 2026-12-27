from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_in_vpag(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a member of the voluntary scheme for branded medicines (VPAG)"
    documentation = (
        "Whether the firm, as a manufacturer or supplier of branded medicines "
        "to the NHS, is a member of the 2024 voluntary scheme for branded "
        "medicines pricing, access and growth (VPAG) in the year. A supplier is "
        "in VPAG or the statutory scheme, not both: the statutory scheme does "
        "not apply to voluntary scheme presentations (SI 2018/345 reg 3(4)(d)). "
        "Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
