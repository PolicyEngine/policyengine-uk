from policyengine_uk.model_api import *


class firm_unpaid_award_sums_over_10000_penalised_promptly(Variable):
    value_type = float
    entity = Firm
    label = "Unpaid tribunal sums over £10,000 penalised, paid within 14 days"
    documentation = (
        "The number of unpaid sums over £10,000, from tribunal awards in "
        "Great Britain, on which the firm paid the £5,000 maximum penalty "
        "in the year, paid within 14 days. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
