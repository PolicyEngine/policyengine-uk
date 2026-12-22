from policyengine_uk.model_api import *


class firm_wales_gp_practice_nhs_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS income of a GP practice (Wales)"
    documentation = (
        "An amount supplied, not a computed rule: contract income the firm "
        "received in the year as a general practice in Wales. England "
        "practice income is in firm_gp_practice_nhs_income. Revenue for a "
        "service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.wales/written-statement-general-medical-services-contract-reform-2025-26"
