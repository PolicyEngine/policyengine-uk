from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_woodland_tree_health_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Woodland Tree Health grants received by the firm"
    documentation = (
        "Woodland Tree Health grants and the Tree Health Pilot, which the "
        "Forestry Commission and Rural Payments Agency pay from Exchequer "
        "funds in England. This is an amount supplied, not a computed rule: "
        "it has 24 items, some paid at actual cost, so the firm supplies "
        "the total received in the year. Grant-funded spending may also "
        "reduce the capital allowances the firm can claim (expenditure met "
        "by a public grant); that is not modelled. The receipt is not "
        "netted off any tax. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/woodland-tree-health-grants-2026/applicants-guide-woodland-tree-health-grants-2026"
