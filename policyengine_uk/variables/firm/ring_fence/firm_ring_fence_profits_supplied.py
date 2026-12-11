from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_profits_supplied(Variable):
    value_type = bool
    entity = Firm
    label = "Firm ring fence profits are supplied"
    documentation = (
        "Whether a company with firm_rd_in_ring_fence_trade has given its ring "
        "fence figures, so its R&D relief is worked out on them. Any ring fence "
        "figure other than 0 counts too, so this is needed only where "
        "firm_ring_fence_profits and the other figures are all really 0. Where "
        "nothing is supplied, the R&D expenditure credit is taxed with ordinary "
        "trading profit, as an approximation. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = ("https://www.legislation.gov.uk/ukpga/2010/4/section/277",)
