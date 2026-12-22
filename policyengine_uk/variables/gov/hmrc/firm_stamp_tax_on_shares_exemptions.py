from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_stamp_tax_on_shares_exemptions(Variable):
    value_type = float
    entity = Firm
    label = "Memo: exemptions from stamp taxes on the firm's share purchases"
    documentation = (
        "A memo line, in no total and not support: the stamp duty or stamp "
        "duty reserve tax the firm does not pay on "
        "firm_exempt_share_purchases because of an exemption or relief, at "
        "gov.hmrc.stamp_taxes_on_shares.rate. It is already netted in "
        "firm_stamp_tax_on_shares, since those purchases are left out of "
        "firm_chargeable_share_purchases. UK listing relief is the separate "
        "memo firm_uk_listing_relief."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/88A",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/99A",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.stamp_taxes_on_shares.rate
        return rate * max_(firm("firm_exempt_share_purchases", period), 0)
