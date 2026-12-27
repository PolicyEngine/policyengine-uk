from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_casino_gross_gaming_yield(Variable):
    value_type = float
    entity = Firm
    label = "Gross gaming yield of the firm's casinos"
    documentation = (
        "The gross gaming yield in the year from all the casino premises "
        "the firm runs: charges for gaming, other than for admission, plus "
        "the stakes staked with the house less the prizes it pays (Finance "
        "Act 1997 s.11(8)-(10)), after losses brought forward (s.11(10ZA)). "
        "A casino with a negative yield counts as nil, and its loss cannot "
        "reduce another casino's yield (s.11(10ZA)): leave out both its "
        "yield here and the casino in firm_casino_premises. Leave out "
        "unregistered gaming. Give the number of premises in "
        "firm_casino_premises. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1997/16/section/11",
        "https://www.legislation.gov.uk/ukpga/1997/16/section/12",
    )
