from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_training_provider_public_funding_income(Variable):
    value_type = float
    entity = Firm
    label = "Public funding received by the firm as a training provider"
    documentation = (
        "An amount supplied, not a computed rule: what public bodies paid the "
        "firm in the year for training it provided. It covers apprenticeship "
        "training and assessment in England (from employers' levy accounts or "
        "government co-investment), apprenticeship units, English and maths "
        "for apprentices, Skills Bootcamps, Help to Grow: Management, and in "
        "Scotland Modern Apprenticeship contributions and the Flexible "
        "Workforce Development Fund. The training provider enters it; an "
        "employer whose staff are trained receives no money and enters "
        "nothing. Leave out the share that employers pay, and leave out "
        "firm_england_adult_skills_fund_income, "
        "firm_england_16_to_19_funding_income and "
        "firm_higher_education_teaching_grant_income, which have their own "
        "variables. Each contract or funding agreement sets its own terms, so "
        "the firm enters what it was paid. It is a sale, already in the "
        "firm's turnover, not support: it is a term of the memo "
        "firm_public_service_income and of no other total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/apprenticeship-technical-funding-guide/apprenticeship-technical-funding-guide-from-august-2026",
        "https://www.gov.uk/government/publications/apprenticeship-unit-funding-rules-2026-to-2027/apprenticeship-unit-funding-rules-august-2026-to-july-2027",
        "https://www.gov.scot/publications/modern-apprenticeship-contribution-rates-review-scope-and-terms-of-reference/",
    ]
