from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_non_residential_lease_npv(Variable):
    value_type = float
    entity = Firm
    label = "Firm net present value of rent on new non-residential leases"
    documentation = (
        "The net present value of the rent payable over the term of the "
        "new non-residential leases the firm takes in the year, as worked "
        "out for the land transaction tax return (Finance Act 2003 Sch 5 "
        "para 3 and its Scottish and Welsh equivalents). Defaults to 0."
    )
    definition_period = YEAR
    uprating = "gov.economic_assumptions.indices.uk_totals.per_capita_gdp"
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5"
