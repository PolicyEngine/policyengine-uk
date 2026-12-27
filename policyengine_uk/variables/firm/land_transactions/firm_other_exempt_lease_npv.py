from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_other_exempt_lease_npv(Variable):
    value_type = float
    entity = Firm
    label = "Firm lease rent net present value exempt under charities, special tax site or other reliefs"
    documentation = (
        "The part of firm_non_residential_lease_npv on new leases granted to "
        "the firm in transactions exempt in full under the reliefs given in "
        "firm_other_exempt_consideration. Defaults to 0, which leaves the "
        "tax unchanged."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/8",
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/6C",
    )
