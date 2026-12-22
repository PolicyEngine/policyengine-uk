from policyengine_uk.model_api import *


class firm_judgment_debt_pound_days_received(Variable):
    value_type = float
    entity = Firm
    label = "Unpaid civil judgment debts owed to the firm, in pound-days"
    documentation = (
        "The sum, over civil court judgment debts that carry interest, of "
        "each unpaid sum times the days from judgment to payment in the "
        "year (the firm as creditor). Do not count the same days as late "
        "payment interest: judgment interest replaces it once judgment is "
        "entered. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
