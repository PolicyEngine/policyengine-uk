from policyengine_uk.model_api import *


class capital_gains_carried_interest(Variable):
    label = "capital gains from carried interest"
    documentation = (
        "Carried interest: to 2025-26 gains chargeable to capital gains tax, "
        "at a flat 32% in 2025-26. Include the receipt in total gains before "
        "any behavioural response. From 2026-27 enter the full qualifying "
        "receipt even if losses reduce total gains to zero. It is removed "
        "from gains and taxed as trading income (carried_interest_profits)."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    dtype = np.float64
    unit = GBP
    quantity_type = FLOW
    reference = "Taxation of Chargeable Gains Act 1992 ss. 1H, 103KA"
    uprating = "gov.economic_assumptions.indices.capital_gains"
