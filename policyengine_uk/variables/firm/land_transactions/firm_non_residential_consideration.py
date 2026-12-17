from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_non_residential_consideration(Variable):
    value_type = float
    entity = Firm
    label = "Firm chargeable consideration on non-residential land purchases"
    documentation = (
        "The chargeable consideration, other than rent, for the "
        "non-residential land transactions the firm makes as purchaser in "
        "the year: the price of freeholds bought and the premiums paid for "
        "new leases. Rent on new leases goes in "
        "firm_non_residential_lease_npv. Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/section/55"
