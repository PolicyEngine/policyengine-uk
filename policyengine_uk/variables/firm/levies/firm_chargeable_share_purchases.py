from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_chargeable_share_purchases(Variable):
    value_type = float
    entity = Firm
    label = "Firm purchases of UK shares chargeable to stamp taxes"
    documentation = (
        "The consideration the firm gave in the year for UK shares it bought "
        "(including shares of foreign companies kept on a UK register, and "
        "rights and options over chargeable shares), where the purchase is "
        "chargeable to stamp duty or stamp duty reserve tax at 0.5%: "
        "acquisitions of companies, stakes in companies and the firm's "
        "purchases of its own shares (Finance Act 1986 s.66). Count shares, "
        "loan notes and other non-cash consideration at their value, and debt "
        "taken on. Where the seller is connected with the firm and the firm "
        "is a company, use the market value if higher, for listed shares "
        "(Finance Act 2019 ss.47, 48) and for unlisted shares paid for wholly "
        "or partly by issuing shares (ss.47A, 48A). Count each purchase once, "
        "whichever of the two taxes it pays. Supply the amount after "
        "exemptions and reliefs. Leave out, for example, purchases by "
        "recognised intermediaries (Finance Act 1986 s.88A), shares in "
        "companies newly listed on or after 27 November 2025 under UK listing "
        "relief (s.89C), unlisted securities traded on a recognised growth "
        "market (ss.99(4B), 99A), private company shares traded on a PISCES "
        "from 3 July 2025 (SI 2025/666), share-for-share insertions of a new "
        "holding company (s.77), transfers between associated companies "
        "(Finance Act 1930 s.42) and paper transfers of £1,000 or under "
        "certified at £1,000 (Finance Act 1999 Sch 13 para 1(3A)); electronic "
        "purchases of that size pay the reserve tax and stay in. Also leave "
        "out transfers charged at 1.5% and the firm's sales of shares. "
        "Negative values are treated as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1986/41/section/87",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/66",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/77",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/88A",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/89C",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/99",
        "https://www.legislation.gov.uk/ukpga/1986/41/section/99A",
        "https://www.legislation.gov.uk/ukpga/Geo5/20-21/28/section/42",
        "https://www.legislation.gov.uk/ukpga/1999/16/schedule/13/paragraph/1",
        "https://www.legislation.gov.uk/ukpga/Vict/54-55/39/section/55",
        "https://www.legislation.gov.uk/ukpga/Vict/54-55/39/section/57",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/47",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/47A",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/48",
        "https://www.legislation.gov.uk/ukpga/2019/1/section/48A",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/85",
        "https://www.legislation.gov.uk/uksi/2025/666/regulation/2/made",
    )
