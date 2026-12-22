from policyengine_uk.model_api import *


class firm_citb_short_qualifications(Variable):
    value_type = float
    entity = Firm
    label = "Short qualifications achieved with a CITB grant"
    documentation = (
        "The number of approved short qualifications at the standard rate "
        "for which the firm received a CITB grant in the year. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
