from policyengine_uk.model_api import *


class firm_england_16_to_19_funding_income(Variable):
    value_type = float
    entity = Firm
    label = "16 to 19 funding received (England)"
    documentation = (
        "An amount supplied, not a computed rule: 16 to 19 funding "
        "allocations the firm received in the year from the Department for "
        "Education as a provider in England. The funding uses national "
        "rates by band, retention, programme weighting, disadvantage and "
        "area cost, on lagged student numbers: more than six inputs, so the "
        "firm supplies the amount. Adult skills, apprenticeship and early "
        "years funding are left out. Revenue for a service sold to the "
        "state, not support: a term of the firm_public_service_income memo, "
        "which is in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/funding-rates-and-formula/16-to-19-funding-2026-to-2027-rates-and-formula"
