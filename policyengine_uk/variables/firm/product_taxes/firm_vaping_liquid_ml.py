from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_vaping_liquid_ml(Variable):
    value_type = float
    entity = Firm
    label = "Vaping liquid the firm releases for consumption, in millilitres"
    documentation = (
        "Millilitres of vaping liquid (Finance Act 2026 s.116) the firm itself "
        "releases for consumption in the UK in the whole model year, from 6 "
        "April to 5 April, as the manufacturer, warehousekeeper or importer "
        "liable for vaping products duty. The volume is "
        "assumed even over the year. The duty starts on 1 October 2026, so in "
        "2026-27 it is charged on 187 of the year's 365 days: a firm that knows "
        "only its volume from 1 October 2026 multiplies it by 365/187. Leave "
        "out exports under duty suspension, which never reach a duty point. "
        "Wholesalers and retailers supply 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "millilitre"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/115",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/116",
    )
