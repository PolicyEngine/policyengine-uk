from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_rd_in_ring_fence_trade(Variable):
    value_type = bool
    entity = Firm
    label = "Firm's R&D is in a ring fence trade"
    documentation = (
        "Whether the firm's qualifying R&D expenditure belongs to a ring "
        "fence trade (oil extraction activities in the UK or on the UK "
        "continental shelf, section 277 of the Corporation Tax Act 2010). "
        "All of the firm's R&D is treated alike. It sets the rate of the R&D "
        "expenditure credit and of the notional tax on it, and nothing else: "
        "the firm's profits are still charged to corporation tax at the "
        "ordinary rates."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/277",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042G",
    )
