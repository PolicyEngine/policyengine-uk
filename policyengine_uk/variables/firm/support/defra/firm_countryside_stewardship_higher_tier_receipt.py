from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_countryside_stewardship_higher_tier_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Countryside Stewardship Higher Tier payments received by the firm"
    documentation = (
        "Countryside Stewardship Higher Tier (CSHT) payments, both annual "
        "actions and capital items, which the Rural Payments Agency pays "
        "from Exchequer funds in England. This is an amount supplied, not a "
        "computed rule: it has 132 actions and 143 capital items, 18 of "
        "them paid at a share of actual cost, so the firm supplies the "
        "total received in the year. Grant-funded spending may also reduce "
        "the capital allowances the firm can claim (expenditure met by a "
        "public grant); that is not modelled. The receipt is not netted off "
        "any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/countryside-stewardship-higher-tier-csht/csht-applicants-guide"
