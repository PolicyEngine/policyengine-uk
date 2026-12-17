from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_packaging_red_share(Variable):
    label = "Share of the firm's household packaging rated red"
    documentation = (
        "Share of the firm's household packaging tonnes with a red RAM "
        "rating, applied to every material. The rest is amber, the base "
        "fee. Ratings that differ by material are not modelled. Modulation starts with the "
        "2026 assessment year (reg 64(1)), so the share has no effect in "
        "2025. A red share above 1 counts as 1, and a negative share as 0. "
        "Defaults to 0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = "/1"
    reference = "https://www.legislation.gov.uk/uksi/2024/1332/regulation/64"
