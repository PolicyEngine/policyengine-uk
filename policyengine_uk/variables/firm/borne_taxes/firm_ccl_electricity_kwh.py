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
        "(Finance Act 2000 Sch. 6 paras. 40 and 42). Exempt and excluded supplies are left out; give those used in "
        "transport, mineralogical or metallurgical processes or other "
        "than as fuel in firm_ccl_exempt_electricity_kwh (a memo line only), "
        "and supplies to facilities in a climate change agreement, for "
        "a firm without the flag, in firm_ccl_reduced_rate_electricity_kwh. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
