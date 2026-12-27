from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_swgs_first_year_hectares(Variable):
    value_type = float
    entity = Firm
    label = "Small Woodland Grant Scheme hectares in their first year"
    documentation = (
        "Hectares of new native woodland the firm plants in the year under an "
        "approved Small Woodland Grant Scheme grant in Northern Ireland (the "
        "round opened on 23 November 2026; minimum 0.2 ha), for which the "
        "first-year 80% of the establishment grant is paid. Read by "
        "firm_ni_small_woodland_grant_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "ha"
    reference = "https://www.daera-ni.gov.uk/news/minister-muir-announces-reopening-small-woodland-grant-scheme"
