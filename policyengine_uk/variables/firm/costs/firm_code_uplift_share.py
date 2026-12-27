from policyengine_uk.model_api import *


class firm_code_uplift_share(Variable):
    value_type = float
    entity = Firm
    label = "Share by which the tribunal increased the awards"
    documentation = (
        "The share by which the tribunal increased the awards in "
        "firm_code_uplift_award_base, as a decimal. The model limits it to "
        "0 to 25% in Great Britain and 10% to 50% in Northern Ireland, so a "
        "share below 10% is read as 10% there. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
