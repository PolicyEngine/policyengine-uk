from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_losses_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence losses brought forward"
    documentation = (
        "Losses of the ring fence trade from earlier years, not yet "
        "relieved, including any ring fence expenditure supplement allowed "
        "for those years. Supply only losses that are not already deducted "
        "in firm_ring_fence_profits, or they are relieved twice. The model "
        "sets them against this year's ring fence profits, after the "
        "allowances and R&D relief it works out, without the 50% "
        "restriction and without using the deductions allowance. Keep them "
        "out of firm_losses_brought_forward. They relieve profits of the "
        "trade, not ring fence chargeable gains, so where "
        "firm_ring_fence_profits includes gains supply no more than the "
        "trade's own profits can absorb. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/45B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303B",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/303D",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/304",
    )
