from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_cluster_area_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence cluster area allowance expenditure"
    documentation = (
        "The company's relievable investment expenditure in the year, incurred "
        "on or after 3 December 2014 for oil-related activities as a licensee "
        "in a licensed area wholly or partly in a cluster area, which "
        "generates cluster area allowance (section 356JF of the Corporation "
        "Tax Act 2010). The spend itself is already deducted in "
        "firm_ring_fence_profits through capital allowances; the model deducts "
        "only the allowance, from the profits that bear the supplementary "
        "charge. Keep it out of firm_ring_fence_investment_expenditure: a field "
        "in a cluster area is not a qualifying oil field for the investment "
        "allowance (section 332B). Supply "
        "firm_ring_fence_cluster_area_relevant_income too. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JF",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/356JE",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332B",
    )
