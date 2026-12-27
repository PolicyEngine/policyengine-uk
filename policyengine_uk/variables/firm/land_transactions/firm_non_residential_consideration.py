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
        "firm_non_residential_lease_npv. Include transactions relieved by "
        "group, reconstruction, charities, special tax site or acquisition "
        "relief: firm_group_relief_consideration, "
        "firm_other_exempt_consideration and "
        "firm_acquisition_relief_consideration say which part is relieved, "
        "and are capped at this total. Defaults to 0. Data calibrated to receipts leaves relieved transactions out; with such data keep the relief inputs at 0, or add the relieved amounts here too."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/section/55"
