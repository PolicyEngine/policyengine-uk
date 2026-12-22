from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_greening_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Greening payments received by the firm in Scotland"
    documentation = (
        "The greening payment in Scotland, paid on the same land as the "
        "Basic Payment Scheme. The Scottish Government pays it from "
        "Exchequer funds (the devolved budget). Formula: the sum over "
        "Scotland's three payment regions of eligible hectares "
        "(firm_scotland_bps_region_1_hectares, _2_ and _3_, floored at 0) "
        "times the region's greening rate "
        "(gov.scottish_government.agriculture.greening.rate). The model "
        "year reads the scheme (calendar) year. Rates are verified for 2025 "
        "and 2026; the rule gives 0 before 2025 (not a finding that nothing "
        "was paid), and no 2027 rate is published, so the 2026 rates are "
        "carried forward, not a forecast. Not modelled: the Ecological Focus "
        "Area condition (5% of arable land in 2026 and 7% in 2027 for "
        "holdings with more than 15 ha of arable land), so every firm is "
        "treated as compliant. The euro-based reduction above €150,000 "
        "applies to the Basic Payment Scheme, not greening. The payment is "
        "a taxable trading receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.ruralpayments.org/news-events/payment-rates-set-for-basic-payment-scheme-and-greening-2026.html",
        "https://www.ruralpayments.org/news-events/payment-rates-set-for-basic-payment-scheme-and-greening-2025.html",
        "https://www.ruralpayments.org/topics/agricultural-reform-programme/enhanced-greening-quick-guide/",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.scottish_government.agriculture.greening.rate
        total = 0
        for region in (1, 2, 3):
            hectares = max_(
                firm(f"firm_scotland_bps_region_{region}_hectares", period), 0
            )
            total = total + hectares * rate[f"region_{region}"]
        return total
