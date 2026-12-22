from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_bps_region_3_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Scottish BPS entitlements activated in payment region 3"
    documentation = (
        "Basic Payment Scheme entitlements the firm activates on eligible "
        "hectares in Scotland's payment region 3 (rough grazing in LFA grazing category A) in the scheme "
        "(calendar) year, one per hectare. Read by "
        "firm_scotland_basic_payment_receipt and "
        "firm_scotland_greening_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.ruralpayments.org/topics/all-schemes/basic-payment-scheme/basic-payment-scheme-full-guidance/main-features---bps/"
