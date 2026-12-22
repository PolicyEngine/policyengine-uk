from policyengine_uk.model_api import *


class firm_written_statement_awards_minimum(Variable):
    value_type = float
    entity = Firm
    label = "Written statement awards at the minimum"
    documentation = (
        "The number of tribunal awards in the year where the firm had not "
        "given a written statement of employment particulars and the "
        "tribunal awarded the minimum (2 weeks' pay). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
