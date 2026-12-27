from policyengine_uk.model_api import *


class firm_tribunal_award_pound_days_late(Variable):
    value_type = float
    entity = Firm
    label = "Unpaid employment tribunal awards, in pound-days"
    documentation = (
        "The sum, over employment tribunal awards the firm paid late in "
        "the year, of each unpaid sum times the days after the 14-day "
        "interest-free period until payment. Great Britain only. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
