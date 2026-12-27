from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_listing_relief(Variable):
    value_type = float
    entity = Firm
    label = "Memo: UK listing relief on the firm's share purchases"
    documentation = (
        "A memo line, in no total and not support: the stamp duty reserve "
        "tax the firm does not pay on firm_uk_listing_relief_share_purchases "
        "because of UK listing relief (Finance Act 1986 s.89C), at "
        "gov.hmrc.stamp_taxes_on_shares.rate. The relief is already netted "
        "in firm_stamp_tax_on_shares, since those purchases are left out of "
        "firm_chargeable_share_purchases. The gain goes to the buyer of the "
        "shares. HMRC forecasts the relief, all buyers, at £35 million in "
        "2026-27 and £45 million in 2027-28."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/89C",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/85",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.stamp_taxes_on_shares.rate
        return rate * max_(firm("firm_uk_listing_relief_share_purchases", period), 0)
