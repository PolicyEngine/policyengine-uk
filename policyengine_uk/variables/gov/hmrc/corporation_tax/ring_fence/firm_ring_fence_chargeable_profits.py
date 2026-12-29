from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_chargeable_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence profits chargeable to corporation tax"
    documentation = (
        "Ring fence profits after R&D relief, not below nil. They are part of "
        "taxable total profits. Losses of other trades cannot reduce them "
        "(section 304), and the model does not set a ring fence loss against "
        "other profits or other years."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/276",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/304",
    )

    def formula(firm, period, parameters):
        return max_(firm("firm_ring_fence_profits_after_rd_relief", period), 0)
