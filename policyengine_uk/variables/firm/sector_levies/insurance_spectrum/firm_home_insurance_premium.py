from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_home_insurance_premium(Variable):
    value_type = float
    entity = Firm
    label = "Home insurance gross written premium, preceding calendar year"
    documentation = (
        "The insurer's gross written premium for home insurance in the "
        "calendar year before the levy year: premiums for the risk of "
        "damage to, or loss of, a dwelling or its contents, after insurance "
        "premium tax and before commission, plus premium on home insurance "
        "business transferred in (SI 2015/1902 reg 6). This is 'X' in the "
        "Flood Re Levy 1 formula. It is a memo input: the market total 'Y' "
        "is not published, so firm_flood_re_levy uses the firm's share "
        "(firm_flood_re_levy_share), not this amount. Defaults to 0."
    )
    definition_period = YEAR
    unit = GBP
    default_value = 0
    hidden_input = True
    reference = "https://www.legislation.gov.uk/uksi/2015/1902/regulation/6"
