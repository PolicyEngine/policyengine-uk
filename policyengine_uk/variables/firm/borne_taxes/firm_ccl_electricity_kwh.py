from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_electricity_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Electricity bearing climate change levy bought by the firm"
    documentation = (
        "Kilowatt hours of electricity supplied to the firm in the year in "
        "taxable supplies for climate change levy: business use, not domestic "
        "or charity non-business use, and not electricity exempt from the levy."
        " The supplier is liable and the firm bears the levy through its bill "
        "(Finance Act 2000 Sch. 6 paras. 40 and 42). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
