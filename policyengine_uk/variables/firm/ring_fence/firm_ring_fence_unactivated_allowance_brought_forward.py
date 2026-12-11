from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_unactivated_allowance_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence unactivated investment allowance brought forward"
    documentation = (
        "Investment allowance from earlier years not yet activated by income "
        "from the field. firm_ring_fence_relevant_income limits its use. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/332FC",)
