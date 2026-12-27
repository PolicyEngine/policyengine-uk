from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_group_relief_lease_npv(Variable):
    value_type = float
    entity = Firm
    label = (
        "Firm lease rent net present value exempt under group or reconstruction relief"
    )
    documentation = (
        "The part of firm_non_residential_lease_npv on new leases granted to "
        "the firm in transactions exempt under group relief or "
        "reconstruction relief, under the conditions given in "
        "firm_group_relief_consideration: for example a lease from another "
        "company in the same 75% group. The exemption covers the whole "
        "transaction, rent included. Defaults to 0, which leaves the tax "
        "unchanged."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2003/14/schedule/7/paragraph/1",
        "https://www.legislation.gov.uk/asp/2013/11/schedule/10",
        "https://www.legislation.gov.uk/anaw/2017/1/schedule/16",
    )
