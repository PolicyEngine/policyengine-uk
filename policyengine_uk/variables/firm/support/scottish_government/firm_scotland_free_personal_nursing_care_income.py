from policyengine_uk.model_api import *


class firm_scotland_free_personal_nursing_care_income(Variable):
    value_type = float
    entity = Firm
    label = "Free personal and nursing care payments received (Scotland)"
    documentation = (
        "An amount supplied, not a computed rule: free personal care and "
        "nursing care payments the firm received in the year from Scottish "
        "councils for residents of its care homes. The national rates for care home residents are £260.30 for personal care and "
        "£117.10 for nursing care from 1 April 2026 (SSI 2026/157), but the "
        "firm's resident weeks and other council fees are not split in a "
        "firm dataset, so the firm supplies the amount. Revenue for a "
        "service sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ssi/2026/157/made"
