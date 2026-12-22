from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_pillar_two_multinational_excess_profit(Variable):
    value_type = float
    entity = Firm
    label = "Firm Pillar Two excess profit for the multinational top-up tax"
    documentation = (
        "The excess profit charged on this firm by the multinational top-up "
        "tax: the sum, over the territories where the group's effective tax "
        "rate is below 15%, of the territory's excess profit (adjusted "
        "profits less losses, less the substance based income exclusion: "
        "Finance (No. 2) Act 2023 s.194(1) Steps 3 and 4) times the share of "
        "its top-up amount charged on this firm. Where the firm is a "
        "responsible member (s.128), the share is its inclusion ratio (with "
        "several members in a territory, the average weighted by the profits "
        "of those in profit, s.193), less the part attributed to another "
        "responsible member through which it holds its interest (ss.200, "
        "201). For undertaxed profits (Chapter 9A), the share is the untaxed "
        "fraction of the top-up amount times the UK proportion times the "
        "firm's part of it (ss.229B, 229D, 229E). There is an untaxed "
        "fraction only where the amount is potentially undertaxed (s.229A): "
        "broadly, where the low-taxed member is, or is in the same territory "
        "as, the ultimate parent, or the ultimate parent is not a responsible "
        "member. Supply none before model year 2025, as that charge starts "
        "with accounting periods commencing on or after 31 December 2024. "
        "Leave out every territory at or above 15%, and every territory with "
        "no top-up amount because of a safe harbour, the de minimis election "
        "or an election under the side-by-side package (Finance Bill 2026-27, "
        "not yet law). For undertaxed profits, also leave out amounts that "
        "are treated as not untaxed: the transitional election for the "
        "ultimate parent's territory (Sch 16 para 12A, which can cover model "
        "year 2025), groups in the first phase of international expansion "
        "(Sch 16A para 7) and the ultimate parent entity safe harbour "
        "(Finance Bill 2026-27, not yet law). Where a qualifying domestic "
        "top-up tax there only reduces the top-up amount (s.194(2)), scale "
        "the excess profit down by the same proportion. Supply it in sterling "
        "for the firm's accounting period. UK excess profit goes in "
        "firm_pillar_two_excess_profit instead. Negative values are treated "
        "as 0. Defaults to 0."
    )
    definition_period = YEAR
    hidden_input = True
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/193",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/194",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/200",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/201",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/229A",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/229B",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/229D",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/229E",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/16/part/2A",
        "https://www.legislation.gov.uk/ukpga/2023/30/schedule/16A/paragraph/7",
        "https://www.gov.uk/government/publications/introduction-of-the-side-by-side-package-and-amendments-to-multinational-top-up-tax-and-domestic-top-up-tax/draft-legislation-accessible-version",
    )
