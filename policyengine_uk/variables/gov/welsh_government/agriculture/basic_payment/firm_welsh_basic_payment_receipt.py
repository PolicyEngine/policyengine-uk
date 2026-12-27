from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_welsh_basic_payment_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Basic Payment Scheme payments received by the firm in Wales"
    documentation = (
        "The Basic Payment Scheme in Wales, tapered from 2026. The Welsh "
        "Government pays it from Exchequer funds (the devolved budget). "
        "Formula: the firm's 2025 BPS value (firm_welsh_bps_2025_value, "
        "floored at 0) times gov.welsh_government.agriculture.basic_payment"
        ".share_of_2025_value_paid: 100% in 2025, 60% in 2026, 40% in 2027, "
        "20% in 2028 and 0 from 2029, when the scheme has closed (S.I. "
        "2025/1282 reg. 3). The model year reads the scheme (calendar) "
        "year. The rule gives 0 before 2025. Not modelled: the reduction "
        "of payments above £150,000 (at least 5% by statute, art. 11 of "
        "Regulation (EU) No 1307/2013 as it applies in Wales), because the "
        "Welsh limits 'reduced to ensure parity with tapering' were not "
        "found on an opened page; and the rule that a farm cannot also "
        "claim the Sustainable Farming Scheme Universal layer. The payment "
        "is a taxable trading receipt; it is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.wales/sustainable-farming-scheme-2026-scheme-description-html",
        "https://www.legislation.gov.uk/wsi/2025/1282/regulation/3/made",
        "https://www.legislation.gov.uk/eur/2013/1307/article/11/wales",
    )

    def formula(firm, period, parameters):
        share = parameters(
            period
        ).gov.welsh_government.agriculture.basic_payment.share_of_2025_value_paid
        value = max_(firm("firm_welsh_bps_2025_value", period), 0)
        return value * share
