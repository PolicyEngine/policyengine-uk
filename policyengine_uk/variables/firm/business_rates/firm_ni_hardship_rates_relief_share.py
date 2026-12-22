from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_ni_hardship_rates_relief_share(Variable):
    value_type = float
    entity = Firm
    label = "Share of the Northern Ireland rates bill remitted for hardship"
    documentation = (
        "Share of the firm's Northern Ireland rates bill, after the other "
        "reliefs, that the Department of Finance reduces or repays as "
        "hardship relief, where there are exceptional circumstances and the "
        "ratepayer would otherwise suffer hardship (Non-Domestic Rating "
        "(Hardship Relief) Regulations (Northern Ireland) 2007). The "
        "Department decides the amount, so this is the share actually "
        "granted, an amount supplied by the firm. Default 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "/1"
    default_value = 0
    reference = ("https://www.legislation.gov.uk/nisr/2007/20/made",)
