from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_losses_brought_forward_financing_costs(Variable):
    value_type = float
    entity = Firm
    label = "Financing costs in ring fence losses brought forward"
    documentation = (
        "How much smaller firm_ring_fence_losses_brought_forward would be "
        "if financing costs had been left out of the ring fence profits and "
        "losses of every earlier year. The supplementary charge is worked "
        "out on that basis (section 330(3)), so its losses brought forward "
        "are the difference; HMRC tracks it in a shadow computation. "
        "Negative where financing costs were income overall. At the default "
        "of 0 the charge gets the same losses as corporation tax, which is "
        "too much relief for a company whose losses came partly from "
        "interest."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/331",
        "https://www.gov.uk/hmrc-internal-manuals/oil-taxation-manual/ot21223",
    )
