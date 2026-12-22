from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_decommissioning_carry_back_repayment(Variable):
    value_type = float
    entity = Firm
    label = "Firm repayment from carrying back a ring fence decommissioning loss"
    documentation = (
        "Amount supplied: the corporation tax and supplementary charge of "
        "earlier accounting periods repaid because the company carries back "
        "this year's ring fence trade loss that comes from decommissioning "
        "allowances: the whole carry-back, including the usual 12 months "
        "(section 37), the 3 years of section 40 and the further periods "
        "ending on or after 17 April 2002 of section 42. The model holds no "
        "earlier years' ring fence profits, so no rule is applied. It covers "
        "only the part of the loss left after this year's ring fence profits "
        "reach nil, and that part must not also reduce any other figure. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/37",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/40",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/42",
    )
