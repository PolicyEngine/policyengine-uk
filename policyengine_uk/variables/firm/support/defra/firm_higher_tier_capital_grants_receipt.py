from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_higher_tier_capital_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Higher Tier Capital Grants received by the firm"
    documentation = (
        "Higher Tier Capital Grants 2026, which the Rural Payments Agency "
        "pays from Exchequer funds in England. This is an amount supplied, "
        "not a computed rule: it has 65 items, 18 of them paid at actual "
        "cost, so the firm supplies the total received in the year. "
        "Grant-funded spending may also reduce the capital allowances the "
        "firm can claim (expenditure met by a public grant); that is not "
        "modelled. The receipt is not netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/higher-tier-capital-grants-2026/applicants-guide-higher-tier-capital-grants-2026"
