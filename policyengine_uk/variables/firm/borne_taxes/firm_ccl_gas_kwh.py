from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_gas_kwh(Variable):
    value_type = float
    entity = Firm
    label = "Gas bearing climate change levy bought by the firm"
    documentation = (
        "Kilowatt hours of gas supplied by a gas utility, or of a kind supplied"
        " by one, in taxable supplies to the firm in the year (Finance Act 2000"
        " Sch. 6 para. 42). Leave out gas used to generate electricity, which "
        "bears the carbon price support rates instead (firm_cps_gas_kwh). "
        "Exempt and excluded supplies are left out; give those used in "
        "transport, mineralogical or metallurgical processes or other "
        "than as fuel in firm_ccl_exempt_gas_kwh (a memo line only), "
        "and supplies to facilities in a climate change agreement, for "
        "a firm without the flag, in firm_ccl_reduced_rate_gas_kwh. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kWh"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
