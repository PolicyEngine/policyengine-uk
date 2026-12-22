from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_susss_ewe_hoggs(Variable):
    value_type = float
    entity = Firm
    label = "Eligible ewe hoggs claimed under SUSSS"
    documentation = (
        "Eligible homebred ewe hoggs the firm claims for under the Scottish "
        "Upland Sheep Support Scheme for the scheme (calendar) year, retained "
        "from 1 December to 31 March, after the firm applies the scheme's "
        "limits: at most one ewe hogg for every four hectares, at least 80% "
        "of its agricultural land in payment region 3 and less than 200 ha in "
        "payment region 1. Read by firm_scottish_upland_sheep_receipt. "
        "Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = "animal"
    reference = "https://www.ruralpayments.org/topics/all-schemes/scottish-upland-sheep-support-scheme/"
