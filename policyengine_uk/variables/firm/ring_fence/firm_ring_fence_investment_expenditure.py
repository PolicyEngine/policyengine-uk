from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_investment_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence investment expenditure"
    documentation = (
        "The company's relievable investment expenditure in the year on "
        "qualifying oil fields: capital spending, and the operating and leasing "
        "spending that regulations add from 8 October 2015. It earns the investment allowance, which "
        "reduces the supplementary charge only up to "
        "firm_ring_fence_relevant_income, so supply that too. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2010/4/section/332C",
        "https://www.legislation.gov.uk/uksi/2017/292",
    )
