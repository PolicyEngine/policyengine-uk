from policyengine_uk.model_api import *


class firm_gp_practice_nhs_income(Variable):
    value_type = float
    entity = Firm
    label = "NHS income of a GP practice (England)"
    documentation = (
        "An amount supplied, not a computed rule: NHS income the firm "
        "received in the year as a general practice in England under a GMS, "
        "PMS or APMS contract. The national global sum is set in a document "
        "not verified, and practice income needs more than six inputs, so "
        "the firm supplies the amount. Revenue for a service sold to the "
        "state, not support: a term of the firm_public_service_income memo, "
        "which is in no total. Scotland, Wales and Northern Ireland "
        "practice income is in firm_scotland_gp_practice_nhs_income, "
        "firm_wales_gp_practice_nhs_income and "
        "firm_ni_gp_practice_nhs_income. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/news/better-access-to-gps-with-same-day-appointments-for-urgent-care"
