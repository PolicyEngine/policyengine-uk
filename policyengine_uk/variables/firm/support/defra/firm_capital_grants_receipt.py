from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_capital_grants_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Capital Grants payments received by the firm"
    documentation = (
        "Capital Grants 2026 payments (hedges, trees, water, air quality "
        "and flood items), which the Rural Payments Agency pays from "
        "Exchequer funds in England. This is an amount supplied, not a "
        "computed rule: it has 80 items with group caps, so the firm "
        "supplies the total received in the year. Grant-funded spending may "
        "also reduce the capital allowances the firm can claim (expenditure "
        "met by a public grant); that is not modelled. The receipt is not "
        "netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/capital-grants-2026/applicants-guide-capital-grants-2026"
