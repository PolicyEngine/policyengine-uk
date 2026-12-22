from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_clean_heat_unmet_target_units(Variable):
    value_type = float
    entity = Firm
    label = "Clean Heat Market Mechanism unmet target units"
    documentation = (
        "Units of the boiler supplier's low-carbon heat target for the scheme "
        "year (1 April to 31 March; model year Y is the scheme year beginning "
        "April Y) that it does not meet by surrendering heat pump certificates "
        "and does not carry forward (Clean Heat Market Mechanism Regulations "
        "2025, SI 2025/81, regs 12, 25, 27 and 28). The target is 6% (2025 "
        "scheme year) or 8% (from 2026) of qualifying gas boiler sales above "
        "19,999 plus oil boiler sales above 999. Supply the figure after "
        "certificates bought or carried over and the carry forward (up to the "
        "greater of 35% of the target or 300 gas / 50 oil units); none of these "
        "is modelled. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 0
