from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ccl_lpg_kg(Variable):
    value_type = float
    entity = Firm
    label = "LPG bearing climate change levy bought by the firm"
    documentation = (
        "Kilograms of petroleum gas or other gaseous hydrocarbon supplied in a "
        "liquid state in taxable supplies to the firm in the year, for heating,"
        " lighting or power (Finance Act 2000 Sch. 6 para. 42). Road fuel LPG "
        "bears fuel duty instead and is firm_lpg_kg; LPG used to generate "
        "electricity is firm_cps_lpg_kg. Exempt and excluded supplies are left out; give those used in "
        "transport, mineralogical or metallurgical processes or other "
        "than as fuel in firm_ccl_exempt_lpg_kg (a memo line only), "
        "and supplies to facilities in a climate change agreement, for "
        "a firm without the flag, in firm_ccl_reduced_rate_lpg_kg. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/42"
