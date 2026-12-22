from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_decommissioning_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence decommissioning expenditure"
    documentation = (
        "General decommissioning expenditure of the company's ring fence trade "
        "covered by an election for the year under section 164 of the Capital "
        "Allowances Act 2001, which gives a special allowance equal to the "
        "expenditure. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "It is not in firm_ring_fence_profits either. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/164",
        "https://www.legislation.gov.uk/ukpga/2010/4/section/330C",
    )
