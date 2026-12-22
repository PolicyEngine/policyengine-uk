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
        "para 3 and its Scottish and Welsh equivalents). Include leases in "
        "relieved transactions: firm_group_relief_lease_npv and "
        "firm_other_exempt_lease_npv say which part is exempt, and are capped "
        "at this total. Defaults to 0."
        " Data calibrated to receipts leaves relieved transactions out; with such data keep the relief inputs at 0, or add the relieved amounts here too."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = "https://www.legislation.gov.uk/ukpga/2003/14/schedule/5"
