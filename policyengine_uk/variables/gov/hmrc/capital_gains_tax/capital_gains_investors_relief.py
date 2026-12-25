from policyengine_uk.model_api import *


class capital_gains_investors_relief(Variable):
    label = "capital gains qualifying for Investors' Relief"
    documentation = (
        "Gains qualifying for Investors' Relief, which has a lifetime limit "
        "of its own. A component of capital_gains, measured before any "
        "behavioural response, not an addition to it: a value entered without "
        "a matching capital_gains total is ignored. Leave these gains out of "
        "capital_gains_badr. capital_gains_tax charges them at the relief "
        "rate, which is the same for both reliefs, up to the limit, applied to "
        "the year's gains as if none of it had been used before, and charges "
        "the excess at the main rates. They respond to a reform as "
        "capital_gains_badr does. No disposal could qualify before 6 April "
        "2019 (s. 169VB(2) and (6)), so the limit is nil until then."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = GBP
    quantity_type = FLOW
    reference = "Taxation of Chargeable Gains Act 1992 Part 5 Ch. 5, ss. 169VC, 169VK"
    uprating = "gov.economic_assumptions.indices.capital_gains"
