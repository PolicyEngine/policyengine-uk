from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_countryside_stewardship_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Countryside Stewardship payments received by the firm"
    documentation = (
        "Countryside Stewardship payments under legacy agreements (Mid "
        "Tier, the earlier Higher Tier and mirror agreements), which the "
        "Rural Payments Agency pays from Exchequer funds for land "
        "management options in England. This is an amount supplied, not a "
        "computed rule: the option rates (from 1 January 2024) are "
        "published without units, which come from each agreement, so the "
        "firm supplies the total received in the year. The receipt is not "
        "netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/revenue-payment-rates-from-january-2024-countryside-stewardship/revenue-options-payment-rate-changes-from-1-january-2024"
