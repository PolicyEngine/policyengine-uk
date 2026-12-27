from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_decommissioning_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence decommissioning loss carry-back repayment"
    documentation = (
        "The supplied repayment of earlier years' corporation tax and "
        "supplementary charge from carrying back a ring fence loss that comes "
        "from decommissioning allowances "
        "(firm_ring_fence_decommissioning_carry_back_repayment), for companies "
        "only and not below nil. Amount supplied: no rule is applied. It "
        "reduces the firm's tax for the year; it is not a payable credit "
        "worked out on the loss."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/40",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/42",
    )

    def formula(firm, period, parameters):
        return max_(
            firm("firm_ring_fence_decommissioning_carry_back_repayment", period), 0
        )
