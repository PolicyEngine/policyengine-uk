from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_swgs_fifth_year_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Small Woodland Grant Scheme hectares in their fifth year"
    documentation = (
        "Hectares of woodland under an approved Small Woodland Grant Scheme "
        "grant (the round opened on 23 November 2026) that are in their "
        "fifth year, for which the remaining 20% of the establishment grant "
        "is paid. Read by firm_ni_small_woodland_grant_receipt. Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.daera-ni.gov.uk/news/minister-muir-announces-reopening-small-woodland-grant-scheme"
