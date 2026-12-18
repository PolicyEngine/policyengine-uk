from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cps_lpg_kg(Variable):
    value_type = float
    entity = Firm
    label = "LPG used to generate electricity bearing carbon price support"
    documentation = (
        "Kilograms of petroleum gas or other gaseous hydrocarbon in a liquid "
        "state arriving in the year at the firm's generating stations in Great "
        "Britain to be used to produce electricity, at the carbon price support"
        " rate (Finance Act 2000 Sch. 6 paras. 24A, 24B and 42A). Defaults to "
        "0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "kilogram"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/24A"
