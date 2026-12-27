from policyengine_uk.model_api import *


class firm_citb_short_apprentice_achievements(Variable):
    value_type = float
    entity = Firm
    label = "Shorter apprenticeships completed with a CITB grant"
    documentation = (
        "The number of CITB achievement grants the firm received in the "
        "year for shorter completions by experienced workers. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
