from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_chargeable_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence profits chargeable to corporation tax"
    documentation = (
        "Ring fence profits after R&D relief and ring fence losses brought "
        "forward (firm_ring_fence_losses_used), not below nil. They are part "
        "of taxable total profits. Losses of other trades cannot reduce them "
        "(section 304)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/276",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/304",
    )

    def formula(firm, period, parameters):
        profits = max_(firm("firm_ring_fence_profits_after_rd_relief", period), 0)
        return profits - firm("firm_ring_fence_losses_used", period)
