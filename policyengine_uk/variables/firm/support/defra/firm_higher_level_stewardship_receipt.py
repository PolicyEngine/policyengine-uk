from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_higher_level_stewardship_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Higher Level Stewardship payments received by the firm"
    documentation = (
        "Environmental Stewardship (Higher Level Stewardship) payments, "
        "which the Rural Payments Agency pays from Exchequer funds under "
        "agreements in England. This is an amount supplied, not a computed "
        "rule: it has 212 option rates (from 1 January 2025) published "
        "without units, which come from each agreement, so the firm "
        "supplies the total received in the year. The receipt is not netted "
        "off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/increase-in-payment-rates-for-higher-level-stewardship-from-2025/payment-rates-from-1-january-2025-higher-level-stewardship"
