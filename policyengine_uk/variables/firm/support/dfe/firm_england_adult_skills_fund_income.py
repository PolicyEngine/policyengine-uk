from policyengine_uk.model_api import *


class firm_england_adult_skills_fund_income(Variable):
    value_type = float
    entity = Firm
    label = "Adult skills fund income (England)"
    documentation = (
        "An amount supplied, not a computed rule: Adult skills fund income "
        "the firm received in the year from the Department for Education or "
        "a mayoral strategic authority in England. Rates vary by band, "
        "learner and site uplifts, and devolved areas set their own. 16 to "
        "19 and apprenticeship funding are left out. Revenue for a service "
        "sold to the state, not support: a term of the "
        "firm_public_service_income memo, which is in no total. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.gov.uk/government/publications/adult-skills-fund-funding-rates-and-formula/adult-skills-fund-funding-rates-and-formula-2026-to-2027"
