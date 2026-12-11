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
        "expenditure credit and of the notional tax on it. Supply the trade's "
        "profits as firm_ring_fence_profits (with "
        "firm_ring_fence_profits_supplied where every ring fence figure is 0), "
        "and the credit or the SME additional deduction goes into them. "
        "Without them, the credit is taxed with ordinary trading profit, as "
        "an approximation."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/277",
        "https://www.legislation.gov.uk/ukpga/2009/4/section/1042G",
    )
