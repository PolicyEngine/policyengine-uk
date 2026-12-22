from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_is_credit_union(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is a credit union"
    documentation = (
        "Whether the firm is a credit union. A credit union pays the FCA's "
        "credit union minimum fee, set by its modified eligible "
        "liabilities, in place of the £1,100 PRA-authorised minimum. "
        "Defaults to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = ("https://handbook.fca.org.uk/handbook/fees4/fees4s20",)
