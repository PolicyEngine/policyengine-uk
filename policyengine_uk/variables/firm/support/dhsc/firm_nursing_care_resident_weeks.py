from policyengine_uk.model_api import *


class firm_nursing_care_resident_weeks(Variable):
    value_type = float
    entity = Firm
    label = "Resident-weeks of NHS-funded nursing care at the standard rate"
    documentation = (
        "The number of resident-weeks in the year for which the firm, as a "
        "care home in England, received NHS-funded nursing care at the "
        "standard rate. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
