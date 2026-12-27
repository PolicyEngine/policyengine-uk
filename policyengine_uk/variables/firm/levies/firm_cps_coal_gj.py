from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_cps_coal_gj(Variable):
    value_type = float
    entity = Firm
    label = "Coal used to generate electricity bearing carbon price support"
    documentation = (
        "Gigajoules, on gross calorific value, of coal and other solid fossil "
        "fuels (Finance Act 2000 Sch. 6 para. 3(1)(d) to (f)) arriving in the "
        "year at the firm's generating stations in Great Britain to be used to "
        "produce electricity, at the carbon price support rate (paras. 24A, 24B"
        " and 42A). Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "gigajoule"
    reference = "https://www.legislation.gov.uk/ukpga/2000/17/schedule/6/paragraph/24A"
