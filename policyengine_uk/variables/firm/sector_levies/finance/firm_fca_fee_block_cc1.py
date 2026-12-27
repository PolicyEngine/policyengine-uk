from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_fca_fee_block_cc1(Variable):
    value_type = bool
    entity = Firm
    label = "Firm is in FCA fee block CC1 (limited consumer credit permission)"
    documentation = (
        "Whether the firm has permission only for credit-related regulated "
        "activities with limited permission (FCA fee block CC1). Defaults "
        "to false."
    )
    definition_period = YEAR
    default_value = False
    hidden_input = True
    reference = (
        "https://handbook.fca.org.uk/handbook/fees4/fees4s20",
        "https://handbook.fca.org.uk/handbook/fees13/fees13s3",
    )
