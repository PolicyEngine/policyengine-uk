from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_older_medicines_top_up_rate(Variable):
    value_type = float
    entity = Firm
    label = "Average top-up payment percentage on older branded medicines"
    documentation = (
        "The firm's average top-up (additional) payment percentage on its older "
        "medicines, weighted by net sales. Per presentation it is 25% where the "
        "average selling price has fallen 10% or less below the reference "
        "price, one point less for each further point of decline, and 0% at 35% "
        "or more (statutory scheme: SI 2018/345 reg 3A; VPAG: 1% to 25% on a "
        "sliding scale). Amount supplied by the firm; not a computed rule: "
        "reference prices and price declines are product data. Capped at the "
        "scheme's maximum. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
