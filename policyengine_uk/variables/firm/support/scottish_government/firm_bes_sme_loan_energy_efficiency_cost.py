from policyengine_uk.model_api import *


class firm_bes_sme_loan_energy_efficiency_cost(Variable):
    value_type = float
    entity = Firm
    label = "Energy efficiency cost funded by a Business Energy Scotland SME loan"
    documentation = (
        "The eligible cost of energy efficiency measures the firm completed "
        "in the year under the Scottish Government's SME Loan Scheme, run by "
        "Business Energy Scotland. Read by "
        "firm_business_energy_scotland_cashback_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://businessenergyscotland.org/smeloan/"
