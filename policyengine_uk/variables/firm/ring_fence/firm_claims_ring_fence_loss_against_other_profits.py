from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_claims_ring_fence_loss_against_other_profits(Variable):
    value_type = bool
    entity = Firm
    label = "Firm claims this year's ring fence loss against its other profits"
    documentation = (
        "Whether the company claims relief for this year's ring fence trade "
        "loss (a negative figure for ring fence profits) against its total "
        "profits of the same year, under section 37(3)(a) of the "
        "Corporation Tax Act 2010. The claim is for the whole loss, as far "
        "as the other profits go. Leave it false for a loss that is group "
        "relief for another company or already carried back. A "
        "decommissioning loss behind "
        "firm_ring_fence_decommissioning_carry_back_repayment must be what "
        "is left after this claim. Defaults to false."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = False
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/44",
    )
