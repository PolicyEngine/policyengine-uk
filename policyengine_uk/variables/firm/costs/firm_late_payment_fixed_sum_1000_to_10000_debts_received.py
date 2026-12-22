from policyengine_uk.model_api import *


class firm_late_payment_fixed_sum_1000_to_10000_debts_received(Variable):
    value_type = float
    entity = Firm
    label = "Late business debts of £1,000 to £9,999.99 on which customers paid the firm the fixed sum"
    documentation = (
        "The number of qualifying business debts of £1,000 to £9,999.99 owed to the firm "
        "on which the customer paid the late payment fixed sum in the year. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
