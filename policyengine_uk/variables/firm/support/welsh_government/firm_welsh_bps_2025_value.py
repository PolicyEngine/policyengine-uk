from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_welsh_bps_2025_value(Variable):
    value_type = float
    entity = Firm
    label = "Welsh Basic Payment Scheme value in 2025, before the taper"
    documentation = (
        "The firm's Basic Payment Scheme value in Wales for the 2025 scheme "
        "year, before the taper: the entitlements it activates times their "
        "2025 value, plus its 2025 redistributive payment and young farmer "
        "payment. The same 2025 figure is entered in every model year; "
        "firm_welsh_basic_payment_receipt applies the year's taper share. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html"
    )
