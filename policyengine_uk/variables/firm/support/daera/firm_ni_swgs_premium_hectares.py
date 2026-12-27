from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_swgs_premium_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Small Woodland Grant Scheme hectares earning the annual premium"
    documentation = (
        "Hectares of woodland under an approved Small Woodland Grant Scheme "
        "grant (the round opened on 23 November 2026) planted on land that "
        "was in agricultural use and within the 10 years of the annual "
        "premium. Read by firm_ni_small_woodland_grant_receipt. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.daera-ni.gov.uk/news/minister-muir-announces-reopening-small-woodland-grant-scheme"
