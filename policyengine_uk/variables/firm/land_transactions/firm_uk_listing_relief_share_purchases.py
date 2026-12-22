from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_uk_listing_relief_share_purchases(Variable):
    value_type = float
    entity = Firm
    label = "Firm share purchases relieved by UK listing relief"
    documentation = (
        "The consideration the firm gave in the year under agreements to buy "
        "chargeable securities in a company first listed on or after 27 "
        "November 2025, whose shares are admitted to trading on a UK "
        "regulated market, within 3 years of its first listing, so that "
        "stamp duty reserve tax does not apply (Finance Act 1986 s.89C, "
        "inserted by Finance Act 2026 s.85), apart from the exclusions for "
        "listing mergers, new holding companies and changes of control "
        "(s.89C(2) to (4)). These purchases are already left out of "
        "firm_chargeable_share_purchases; this input only feeds the memo "
        "firm_uk_listing_relief and changes no tax. Defaults to 0; negative "
        "values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/89C",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/85",
    )
