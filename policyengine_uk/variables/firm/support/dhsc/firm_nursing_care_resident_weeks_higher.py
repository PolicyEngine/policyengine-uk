from policyengine_uk.model_api import *


class firm_nursing_care_resident_weeks_higher(Variable):
    value_type = float
    entity = Firm
    label = "Resident-weeks of NHS-funded nursing care at the higher rate"
    documentation = (
        "The number of resident-weeks in the year for which the firm "
        "received NHS-funded nursing care at the higher rate (residents on "
        "the high band before October 2007). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
