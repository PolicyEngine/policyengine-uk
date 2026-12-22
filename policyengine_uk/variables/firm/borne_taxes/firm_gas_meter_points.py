from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_gas_meter_points(Variable):
    value_type = float
    entity = Firm
    label = "Gas meter points supplying the firm"
    documentation = (
        "Average number of gas supply meter points through which a licensed gas "
        "supplier supplied the firm on each day of the year. The Green Gas Levy "
        "is charged per meter point per day (Green Gas Support Scheme "
        "Regulations 2021 regs. 39 and 40): the supplier is liable and the firm "
        "bears it through its bill. Defaults to 0, which charges no Green Gas "
        "Levy. Negative values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2021/1335/regulation/40"
