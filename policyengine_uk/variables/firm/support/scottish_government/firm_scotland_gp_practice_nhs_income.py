from policyengine_uk.model_api import *


class firm_scotland_gp_practice_nhs_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS income of a GP practice (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: Contract income the firm "
        "received in the year as a general practice in Scotland. England "
        "practice income is in firm_gp_practice_nhs_income. Revenue for a "
        "service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.parliament.scot/chamber-and-committees/research-prepared-for-parliament/research-briefings/2026/8/13/sb-2655/funding-primary-care"
