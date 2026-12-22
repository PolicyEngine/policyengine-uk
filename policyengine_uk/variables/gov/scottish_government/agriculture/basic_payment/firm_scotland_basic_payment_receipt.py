from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scotland_basic_payment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Basic Payment Scheme payments received by the firm in Scotland"
    documentation = (
        "The Basic Payment Scheme in Scotland (Tier 1 base payment). The "
        "Scottish Government pays it from Exchequer funds (the devolved "
        "budget). Formula: the sum over Scotland's three payment regions of "
        "entitlements activated (firm_scotland_bps_region_1_hectares, _2_ "
        "and _3_, floored at 0) times the region's rate "
        "(gov.scottish_government.agriculture.basic_payment.rate). The model "
        "year reads the scheme (calendar) year, paid mostly from September. "
        "Rates are verified for 2025 and 2026; the rule gives 0 before 2025 "
        "(not a finding that nothing was paid), and no 2027 rate is "
        "published, so the 2026 rates are carried forward, not a forecast. "
        "Not modelled: the reduction of payments above €150,000 (5%, and "
        "100% above €600,000; art. 11 of Regulation (EU) No 1307/2013 as it "
        "applies in Scotland). The thresholds are in euros and the law "
        "check gives no sterling conversion for any year, so no reduction "
        "is applied in any year. Also not modelled: the minimum claim of 3 "
        "entitlements on 3 ha. The payment is a taxable trading receipt; it "
        "is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.ruralpayments.org/news-events/payment-rates-set-for-basic-payment-scheme-and-greening-2026.html",
        "https://www.ruralpayments.org/news-events/payment-rates-set-for-basic-payment-scheme-and-greening-2025.html",
        "https://www.legislation.gov.uk/eur/2013/1307/article/11",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.scottish_government.agriculture.basic_payment.rate
        total = 0
        for region in (1, 2, 3):
            hectares = max_(
                firm(f"firm_scotland_bps_region_{region}_hectares", period), 0
            )
            total = total + hectares * rate[f"region_{region}"]
        return total
