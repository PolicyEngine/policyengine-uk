from policyengine_uk.model_api import *


class firm_scotland_nhs_eye_care_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS eye care income (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: fees for eye examinations "
        "and other ophthalmic services the firm received in the year from "
        "the health service in Scotland. England sight test fees are in "
        "firm_nhs_sight_test_income; optical vouchers are left out. Revenue "
        "for a service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.parliament.scot/chamber-and-committees/research-prepared-for-parliament/research-briefings/2026/8/13/sb-2655/funding-primary-care"
