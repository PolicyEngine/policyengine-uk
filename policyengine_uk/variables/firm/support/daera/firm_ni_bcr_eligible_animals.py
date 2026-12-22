from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_bcr_eligible_animals(Variable):
    value_type = float
    entity = Firm
    label = "Animals eligible for the Beef Carbon Reduction Scheme"
    documentation = (
        "Clean beef cattle the firm claims for under Northern Ireland's Beef "
        "Carbon Reduction Scheme in the scheme (calendar) year: born and "
        "bred in Northern Ireland, kept on the holding for 60 of the last "
        "100 days and slaughtered at or below the year's maximum age (27 "
        "months in 2026, 26 months in 2027). The firm must also claim the "
        "Farm Sustainability Payment. Read by "
        "firm_ni_beef_carbon_reduction_receipt. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "animal"
    reference = "https://www.daera-ni.gov.uk/articles/beef-carbon-reduction-scheme-qa"
