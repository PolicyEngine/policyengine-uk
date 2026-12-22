from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scottish_upland_sheep_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Scottish Upland Sheep Support Scheme payments received by the firm"
    documentation = (
        "The Scottish Upland Sheep Support Scheme, coupled support per "
        "eligible homebred ewe hogg. The Scottish Government pays it from "
        "Exchequer funds (the devolved budget). Formula: eligible ewe hoggs "
        "(firm_susss_ewe_hoggs, floored at 0) times "
        "gov.scottish_government.agriculture.upland_sheep.rate (£64.80 for "
        "2025). The model year reads the scheme (calendar) year; each year "
        "is paid from about May of the next, so in the next fiscal year. "
        "Rates are verified for 2024 and 2025; the rule gives 0 before 2024 "
        "(not a finding that nothing was paid). The 2026 rate is not yet "
        "set, so the 2025 rate is carried forward, not a forecast. Not "
        "modelled: the limit of one ewe hogg for every four hectares (the "
        "page does not say which hectares) and the land conditions (at "
        "least 80% in payment region 3, less than 200 ha in region 1); the "
        "input already applies them. The payment is a taxable trading "
        "receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.ruralpayments.org/news-events/scottish-upland-sheep-support-scheme--susss--2025-payments.html",
        "https://www.ruralpayments.org/topics/all-schemes/scottish-upland-sheep-support-scheme/",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.scottish_government.agriculture.upland_sheep.rate
        return max_(firm("firm_susss_ewe_hoggs", period), 0) * rate
