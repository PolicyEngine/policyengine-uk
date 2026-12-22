from policyengine_uk.model_api import *


class firm_late_payment_fixed_sum_10000_and_over_debts_received(Variable):
    value_type = float
    entity = Firm
    label = "Late business debts of £10,000 or more on which customers paid the firm the fixed sum"
    documentation = (
        "The number of qualifying business debts of £10,000 or more owed to the firm "
        "on which the customer paid the late payment fixed sum in the year. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
