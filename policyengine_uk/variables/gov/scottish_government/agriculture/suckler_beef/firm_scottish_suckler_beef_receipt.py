from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_scottish_suckler_beef_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Scottish Suckler Beef Support Scheme payments received by the firm"
    documentation = (
        "The Scottish Suckler Beef Support Scheme, coupled support per "
        "eligible calf. The Scottish Government pays it from Exchequer funds "
        "(the devolved budget). Formula: eligible mainland calves "
        "(firm_ssbss_mainland_calves) times the mainland rate plus eligible "
        "island calves (firm_ssbss_island_calves) times the islands rate, "
        "inputs floored at 0, rates under "
        "gov.scottish_government.agriculture.suckler_beef.rate (2025: "
        "£127.20 and £175.90). The model year reads the scheme (calendar) "
        "year; each year is paid from about April of the next, so in the "
        "next fiscal year. Rates are verified for 2024 and 2025; the rule "
        "gives 0 before 2024 (not a finding that nothing was paid). The 2026 "
        "rate is not yet set, so the 2025 rates are carried forward, not a "
        "forecast; the real rate is the budget divided by the calves "
        "claimed. Not modelled: the eligibility conditions, which the inputs "
        "already apply. The payment is a taxable trading receipt; it is not "
        "netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.ruralpayments.org/news-events/scottish-suckler-beef-support-scheme--ssbss--2025-payments.html",
        "https://www.ruralpayments.org/news-events/scottish-suckler-beef-support-scheme--ssbss--2024-payments-to-commence.html",
        "https://www.ruralpayments.org/topics/all-schemes/scottish-suckler-beef-support-scheme/",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.scottish_government.agriculture.suckler_beef.rate
        mainland = max_(firm("firm_ssbss_mainland_calves", period), 0)
        islands = max_(firm("firm_ssbss_island_calves", period), 0)
        return mainland * rate.mainland + islands * rate.islands
