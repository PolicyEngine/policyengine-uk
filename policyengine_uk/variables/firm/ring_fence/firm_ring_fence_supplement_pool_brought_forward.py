from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_supplement_pool_brought_forward(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence expenditure supplement pool brought forward"
    documentation = (
        "The ring fence pool at the end of the previous year: ring fence "
        "losses and supplement of earlier periods, less the reductions for "
        "relief given and for unrelieved group ring fence profits. It can "
        "differ from firm_ring_fence_losses_brought_forward, because the "
        "group reduction lowers the pool and not the losses, so it is "
        "supplied separately. For the seventh to tenth periods of claim, "
        "supply it after losses from before 5 December 2013 are taken out "
        "(section 328A). It has no effect on tax for the year. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/325",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/326",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/328A",
    )
