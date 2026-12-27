from policyengine_uk.model_api import *


class firm_eypp_hours(Variable):
    value_type = float
    entity = Firm
    label = "Funded hours attracting the early years pupil premium"
    documentation = (
        "The number of funded hours in the year the firm delivered in "
        "England for children eligible for the early years pupil premium. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
