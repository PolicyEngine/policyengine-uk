from policyengine_uk.model_api import *


class firm_foundation_apprentice_progressions(Variable):
    value_type = float
    entity = Firm
    label = "Foundation apprentices who moved to a full apprenticeship"
    documentation = (
        "The number of foundation apprentices for whom the firm received "
        "the progression payment in the year, on moving to a full "
        "apprenticeship with the firm (England). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
