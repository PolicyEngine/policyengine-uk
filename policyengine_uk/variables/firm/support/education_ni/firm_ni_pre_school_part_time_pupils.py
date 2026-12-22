from policyengine_uk.model_api import *


class firm_ni_pre_school_part_time_pupils(Variable):
    value_type = float
    entity = Firm
    label = "Funded part-time pre-school pupils in Northern Ireland"
    documentation = (
        "The number of funded part-time pupils the firm took in the year as "
        "a voluntary or private pre-school provider in Northern Ireland. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
