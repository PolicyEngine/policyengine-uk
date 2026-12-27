from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ring_fence_plant_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Firm ring fence plant and machinery expenditure"
    documentation = (
        "Expenditure the company incurs in the year on plant or machinery for "
        "use wholly for the purposes of its ring fence trade, not excluded by "
        "section 46 (cars and other general exclusions), which is first-year "
        "qualifying expenditure under section 45F of the Capital Allowances "
        "Act 2001. "
        "An amount not already deducted in firm_taxable_trading_profit or firm_non_trading_profits. "
        "It is not in firm_ring_fence_profits either, and is kept out of the "
        "ordinary plant inputs behind firm_capital_allowances. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2001/2/section/45F",
        "https://www.legislation.gov.uk/ukpga/2001/2/section/46",
    )
