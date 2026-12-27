from policyengine_uk.model_api import *


class firm_england_early_years_entitlement_income(Variable):
    value_type = float
    entity = Firm
    label = "Funded early years entitlement income (England)"
    documentation = (
        "An amount supplied, not a computed rule: Payments the firm "
        "received in the year from councils in England for funded early "
        "years entitlement hours (the entitlements for children of working "
        "parents, the 15 hours for disadvantaged two-year-olds and the "
        "universal 15 hours for three and four-year-olds). Each council "
        "sets its own provider rate, so the firm supplies the amount. The "
        "pupil premium and disability access fund are in "
        "firm_early_years_supplement_income. Revenue for a service sold to "
        "the state, not support: a term of the firm_public_service_income "
        "memo, which is in no total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/early-years-funding-2026-to-2027/2026-to-2027-early-years-national-funding-formulae-technical-note"
