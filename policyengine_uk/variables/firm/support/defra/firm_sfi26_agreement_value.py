from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_sfi26_agreement_value(Variable):
    value_type = float
    entity = Firm
    label = "SFI26 agreement value in the year"
    documentation = (
        "Annual value of the firm's Sustainable Farming Incentive 2026 "
        "(SFI26) agreement: the published action rates times the hectares "
        "or units in the agreement, before the SFI26 cap. Supplied as an "
        "amount, because action rates and units differ by action. Read by "
        "firm_sfi_receipt, which applies the cap. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/sustainable-farming-incentive-2026-sfi26/sfi26-scheme-rules-and-guidance"
