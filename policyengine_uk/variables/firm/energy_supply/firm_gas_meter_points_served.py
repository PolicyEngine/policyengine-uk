from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_gas_meter_points_served(Variable):
    value_type = float
    entity = Firm
    label = "Gas meter points the firm serves as a licensed gas supplier"
    documentation = (
        "For a licensed gas supplier that is a fossil fuel supplier, the "
        "average number of supply meter points it served on each day of the "
        "year (Green Gas Support Scheme Regulations 2021 regs. 2 and 40). It "
        "drives firm_supplier_obligation_green_gas_levy, a memo never added to "
        "any total. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2021/1335/regulation/40"
