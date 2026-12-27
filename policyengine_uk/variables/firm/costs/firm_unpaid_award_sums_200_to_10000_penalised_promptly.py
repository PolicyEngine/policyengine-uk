from policyengine_uk.model_api import *


class firm_unpaid_award_sums_200_to_10000_penalised_promptly(Variable):
    value_type = float
    entity = Firm
    label = "Unpaid tribunal sums of £200 to £10,000 penalised, paid within 14 days"
    documentation = (
        "The total of unpaid sums from £200 to £10,000, from tribunal "
        "awards in Great Britain, on which the firm paid a 50% penalty in "
        "the year, paid within 14 days. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
