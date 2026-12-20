from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_casino_premises(Variable):
    value_type = int
    entity = Firm
    label = "Number of casino premises the firm runs"
    documentation = (
        "How many premises firm_casino_gross_gaming_yield comes from. "
        "Gaming duty bands apply to each of them for each six months, so "
        "the yield is split equally between them. Connected premises that "
        "HMRC directs to be treated as one count once (Finance Act 1997 "
        "s.11(6)). Leave out a casino with a negative yield, as that input "
        "does (s.11(10ZA)). Defaults to 1; a value below 1 counts as 1."
    )
    definition_period = YEAR
    hidden_input = True
    default_value = 1
    reference = ("https://www.legislation.gov.uk/ukpga/1997/16/section/11",)
