from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_supplement_pool_reductions(Variable):
    value_type = float
    entity = Firm
    label = "Further reductions in the ring fence expenditure supplement pool"
    documentation = (
        "Reductions of the ring fence pool in the year that the model "
        "cannot work out: ring fence profits of other companies in the "
        "group that are chargeable to corporation tax for the year (section "
        "328), the part of this year's loss that is group relief, is "
        "carried back or could have been set against ring fence profits of "
        "earlier periods (section 323), and relief the company gave up by a "
        "claim (section 327(4)(b)). Defaults to 0, which overstates the "
        "supplement of a company with any of them."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/313",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/323",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/327",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/328",
    )
