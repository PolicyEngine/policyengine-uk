from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_stamp_tax_on_shares(Variable):
    value_type = float
    entity = Firm
    label = "Stamp taxes on shares paid by the firm"
    documentation = (
        "Stamp duty and stamp duty reserve tax on the UK shares the firm "
        "buys: 0.5% of the consideration for chargeable purchases "
        "(firm_chargeable_share_purchases), its own shares included. The "
        "buyer is liable for the reserve tax (Finance Act 1986 s.91), and "
        "stamp duty is charged on the return of a company's purchase of its "
        "own shares (s.66). A purchase pays one of the two taxes: duly "
        "stamping the transfer cancels the reserve tax (s.92). It covers "
        "only purchases by the firms in the firm table. Other buyers, such as "
        "overseas investors and UK households, pay the tax too, so never "
        "compare it with total receipts from stamp taxes on shares (£4.73 "
        "billion in 2025-26) or the OBR's forecast of them. A reform to the "
        "rate, abolition included, scores only the part those firms pay. The "
        "Securities Transfer Tax (Finance Bill 2026-27, not yet law), due to "
        "replace both taxes from late 2027, has a main charge of 0.5% and "
        "would not change the rate. The 1.5% charge on transfers into "
        "depositary receipt schemes and clearance services (ss.67, 70, 93, "
        "96) is firm_stamp_tax_on_shares_higher_rate. Not modelled: the stamp "
        "duty exemption for paper transfers of £1,000 or under certified at "
        "£1,000 "
        "(leave them out of the input; electronic purchases of that size pay "
        "the reserve tax and stay in), and rounding."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/87",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/91",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/66",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/92",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/13/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/13/paragraph/3",
        "https://www.gov.uk/government/publications/securities-transfer-tax-modernisation-of-the-stamp-taxes-on-shares-framework/draft-legislation-accessible-version",
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
        "https://www.gov.uk/government/statistics/uk-stamp-tax-statistics/annual-stamp-tax-statistics-2025-to-2026-commentary",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.stamp_taxes_on_shares.rate
        return rate * max_(firm("firm_chargeable_share_purchases", period), 0)
