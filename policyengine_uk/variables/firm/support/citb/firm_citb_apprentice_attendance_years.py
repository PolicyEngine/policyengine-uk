from policyengine_uk.model_api import *


class firm_citb_apprentice_attendance_years(Variable):
    value_type = float
    entity = Firm
    label = "Apprentice-years of CITB attendance grant"
    documentation = (
        "The number of apprentice-years for which the firm received the "
        "CITB attendance grant in the year (count a 13-week payment as "
        "0.25). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
