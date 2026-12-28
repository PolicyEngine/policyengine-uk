from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_supplement_periods_claimed(Variable):
    value_type = int
    entity = Firm
    label = "Earlier periods with ring fence expenditure supplement claimed"
    documentation = (
        "Number of earlier accounting periods for which the company has "
        "claimed ring fence expenditure supplement, before or after its "
        "trade began, counting claims for exploration expenditure "
        "supplement before 2006. At 10 no more can be claimed. The periods "
        "need not be consecutive. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/311",)
