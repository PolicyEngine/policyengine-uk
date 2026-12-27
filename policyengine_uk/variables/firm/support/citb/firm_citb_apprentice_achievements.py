from policyengine_uk.model_api import *


class firm_citb_apprentice_achievements(Variable):
    value_type = float
    entity = Firm
    label = "Apprenticeships of 12 months or more completed with a CITB grant"
    documentation = (
        "The number of CITB achievement grants the firm received in the "
        "year for completed apprenticeships of 12 months or more. Defaults "
        "to 0."
    )
    definition_period = YEAR
    hidden_input = True
