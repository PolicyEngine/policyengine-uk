from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_connected_companies_rd_expenditure(Variable):
    value_type = float
    entity = Firm
    label = "Relevant R&D expenditure of the firm's connected companies"
    documentation = (
        "Relevant R&D expenditure in the year of every company connected "
        "with the firm on any day in it, including companies outside the UK, "
        "not counting the firm itself. It counts in the R&D intensity test "
        "(section 1045ZA(3)-(4) and (8) of the Corporation Tax Act 2009) and "
        "not in the firm's own credit. Payments to another connected company "
        "can count here even though they are left out of total relevant "
        "expenditure (section 1045ZA(6)(a) and (7)(a))."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    default_value = 0
    reference = "https://www.legislation.gov.uk/ukpga/2009/4/section/1045ZA"
