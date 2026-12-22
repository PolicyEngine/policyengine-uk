from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_flood_re_levy_share(Variable):
    value_type = float
    entity = Firm
    label = "Firm share of Flood Re Levy 1"
    documentation = (
        "The insurer's home insurance gross written premium for the "
        "preceding calendar year divided by the sum of all relevant "
        "insurers' premium for that year (X / Y in SI 2015/1902 reg 8). "
        "Flood Re works this out from the returns insurers make under reg 7; "
        "the market total Y is not published on any HTML page found, so the "
        "share is supplied by the firm (for example from Flood Re's levy "
        "request). Clipped to between 0 and 1. Defaults to 0."
    )
    definition_period = YEAR
    unit = "/1"
    default_value = 0
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2015/1902/regulation/8"
