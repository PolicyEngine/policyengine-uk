from policyengine_uk.model_api import *


class firm_youth_jobs_grant_second_instalments(Variable):
    value_type = float
    entity = Firm
    label = "Youth Jobs Grant second instalments received"
    documentation = (
        "The number of funded hires for which the firm received the second "
        "Youth Jobs Grant instalment in the year. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
