from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_onshore_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence onshore allowance expenditure"
    documentation = (
        "The company's relievable capital expenditure in the year on onshore "
        "oil-related activities at qualifying sites, first authorised for "
        "development on or after 5 December 2013 and not over the 7 million "
        "tonne production limit, which generates onshore allowance (section "
        "356C of the Corporation Tax Act 2010). The spend itself is already "
        "deducted in firm_ring_fence_profits through capital allowances; the "
        "model deducts only the allowance, from the profits that bear the "
        "supplementary charge. Keep it out of "
        "firm_ring_fence_investment_expenditure, which it cannot also earn "
        "(section 332DC). Supply firm_ring_fence_onshore_relevant_income too. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356C",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356CA",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332DC",
    )
