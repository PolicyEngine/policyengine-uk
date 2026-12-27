from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_bank_levy_long_term_liabilities(Variable):
    value_type = float
    entity = Firm
    label = "Firm bank levy long-term chargeable equity and liabilities"
    documentation = (
        "The bank's (or banking group's) long-term chargeable equity and "
        "liabilities for the bank levy for the chargeable period (Finance "
        "Act 2011 Sch 19 Part 4), before the allowance: from 2021 its UK "
        "balance sheet only. Supply the amount for a 12-month chargeable "
        "period. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2011/11/schedule/19"
