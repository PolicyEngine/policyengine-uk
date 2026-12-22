from policyengine_uk.model_api import *


class firm_adult_social_care_council_fee_income(Variable):
    value_type = float
    entity = Firm
    label = "Council fees for adult social care"
    documentation = (
        "An amount supplied, not a computed rule: Fees the firm received in "
        "the year from councils in England for adult social care. Councils "
        "set or negotiate their own fees, so the firm supplies the amount. "
        "Exclude NHS-funded nursing care, which is in "
        "firm_nhs_nursing_care_income. Revenue for a service sold to the "
        "state, not support: a term of the firm_public_service_income memo, "
        "which is in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/market-sustainability-and-improvement-fund-2026-to-2027-care-provider-fees/market-sustainability-and-improvement-fund-msif-provider-fee-reporting-2026-to-2027"
