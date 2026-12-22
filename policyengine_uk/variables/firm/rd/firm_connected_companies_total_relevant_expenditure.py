from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_connected_companies_total_relevant_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Total relevant expenditure of the firm's connected companies"
    documentation = (
        "Total relevant expenditure in the year of every company connected "
        "with the firm on any day in it, including companies outside the UK, "
        "not counting the firm itself and leaving out payments between "
        "connected companies. It counts in the denominator of the R&D "
        "intensity test (section 1045ZA(3)-(6) of the Corporation Tax Act "
        "2009)."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1045ZA"
