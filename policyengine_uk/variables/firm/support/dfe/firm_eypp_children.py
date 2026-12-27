from policyengine_uk.model_api import *


class firm_eypp_children(Variable):
    value_type = float
    entity = Firm
    label = "Children eligible for the early years pupil premium"
    documentation = (
        "The number of children eligible for the early years pupil premium "
        "the firm took in the year (England). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
