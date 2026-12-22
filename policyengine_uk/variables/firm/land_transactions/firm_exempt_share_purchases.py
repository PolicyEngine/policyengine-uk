from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_exempt_share_purchases(Variable):
    value_type = float
    entity = Firm
    label = "Firm share purchases exempt from stamp taxes on shares"
    documentation = (
        "The consideration the firm gave in the year for securities that "
        "would be chargeable at 0.5% but for an exemption or relief other "
        "than UK listing relief: for example purchases by a recognised "
        "intermediary (Finance Act 1986 s.88A), unlisted securities traded "
        "on a recognised growth market (ss.99(4B), 99A), private company "
        "shares traded on a PISCES (SI 2025/666), share-for-share insertions "
        "of a new holding company (s.77) and transfers between associated "
        "companies (Finance Act 1930 s.42). These purchases are already left "
        "out of firm_chargeable_share_purchases; this input only feeds the "
        "memo firm_stamp_tax_on_shares_exemptions and changes no tax. Leave "
        "out paper transfers of £1,000 or under certified at £1,000 (Finance "
        "Act 1999 Sch 13 para 1(3A)): stamp duty on them would be at most £5 "
        "each. Defaults to 0; negative values count as 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/88A",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/99A",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/77",
        "https://www.legislation.gov.uk/ukpga/Geo5/20-21/28/section/42",
        "https://www.legislation.gov.uk/uksi/2025/666/regulation/2/made",
    )
