from policyengine_uk.model_api import *


class firm_late_commercial_debt_pound_days_received(Variable):
    value_type = float
    entity = Firm
    label = "Late commercial debts owed to the firm, in pound-days"
    documentation = (
        "The sum, over qualifying business-to-business debts customers "
        "paid late to the firm in the year on which statutory interest is "
        "claimed, of each debt times the days it was late. Statutory "
        "interest under the Late Payment of Commercial Debts (Interest) "
        "Act 1998 is this times the yearly rate, divided by 365. Enter "
        "only debts where interest was paid. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
