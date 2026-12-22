from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfi23_and_sfi24_agreement_value(Variable):
    value_type = float
    entity = Firm
    label = "SFI23 and SFI24 agreement payments in the year"
    documentation = (
        "Payments in the year under the firm's Sustainable Farming Incentive "
        "agreements from the SFI 2023 offer and the SFI24 offer, including "
        "the SFI24 management payment and per-agreement payments. Supplied "
        "as an amount, because action rates and units differ by action and "
        "agreement vintage. Read by firm_sfi_receipt, which applies no cap. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
