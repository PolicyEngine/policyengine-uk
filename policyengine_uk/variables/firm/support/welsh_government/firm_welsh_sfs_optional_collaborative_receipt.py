from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_welsh_sfs_optional_collaborative_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Sustainable Farming Scheme Optional and Collaborative layer payments received by the firm"
    documentation = (
        "Payments under the Optional and Collaborative layers of the Welsh "
        "Sustainable Farming Scheme (capital grants and optional action "
        "payments) paid in the year. The Welsh Government pays them from "
        "Exchequer funds (the devolved budget). Applications are scored and "
        "ranked within each strand's budget. This is an amount supplied, not "
        "a computed rule: the firm enters the amount it received, and nothing "
        "is calculated. It is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.wales/sustainable-farming-scheme-optional-and-collaborative-layers-overview-support-available-2026-html"
