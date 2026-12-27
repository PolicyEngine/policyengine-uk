from policyengine_uk.model_api import *


class firm_written_statement_awards_higher(Variable):
    value_type = float
    entity = Firm
    label = "Written statement awards at the higher amount"
    documentation = (
        "The number of tribunal awards in the year where the firm had not "
        "given a written statement and the tribunal awarded the higher "
        "amount (4 weeks' pay). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
