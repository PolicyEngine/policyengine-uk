from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_egl_allowance_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of the electricity generator levy allowance"
    documentation = (
        "Share of the £10 million electricity generator levy revenue "
        "allowance given to this firm. The allowance belongs to the "
        "generating undertaking, which may be a group (Finance (No. 2) Act "
        "2023 ss.279(6) and 280(1)); where a group is split over several "
        "firm rows, this model convention spreads the allowance between "
        "them, so the shares should sum to at most one. The default of 1 "
        "gives a stand-alone undertaking the whole allowance. Values are "
        "clipped to between 0 and 1."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 1
    reference = "https://www.legislation.gov.uk/ukpga/2023/30/section/279"
