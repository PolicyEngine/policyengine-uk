from policyengine_uk.model_api import *


class firm_unpaid_award_sums_under_200_penalised_promptly(Variable):
    value_type = float
    entity = Firm
    label = "Unpaid tribunal sums under £200 penalised, paid within 14 days"
    documentation = (
        "The number of unpaid sums under £200, from tribunal awards in "
        "Great Britain, on which the firm paid the £100 minimum penalty in "
        "the year, paid within 14 days. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
