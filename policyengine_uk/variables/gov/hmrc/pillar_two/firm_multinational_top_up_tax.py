from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_multinational_top_up_tax(Variable):
    value_type = float
    entity = Firm
    label = "Multinational top-up tax"
    documentation = (
        "Multinational top-up tax (Finance (No. 2) Act 2023 Part 3), for "
        "accounting periods beginning on or after 31 December 2023: for a "
        "firm in scope (firm_pillar_two_in_scope), the minimum rate less the "
        "effective tax rate of its group's low-taxed territories "
        "(firm_pillar_two_multinational_effective_tax_rate), if positive, "
        "times the excess profit there charged on this firm "
        "(firm_pillar_two_multinational_excess_profit). It covers both parts "
        "of the charge in s.123: top-up amounts attributed to the firm as a "
        "responsible member and, from model year 2025, untaxed amounts "
        "allocated to it (undertaxed profits). The inputs are averages over "
        "territories, which gives the exact charge at the 15% rate. A rate "
        "below 0 counts as 0: where a territory has a profit and its covered "
        "taxes are negative, s.202 sets its rate at 0% for the period. A "
        "reform to the minimum rate is not exact. After a rise, the reformed "
        "liability can be too low, so the revenue gained is understated: "
        "territories between 15% and the new rate, and those whose own "
        "domestic top-up tax covers the whole top-up at 15%, are not in the "
        "inputs, and excess profit scaled down for a part credit grows too "
        "little with the rate. After a cut, it can be too low, as the average "
        "rate hides a territory still below the new minimum, or too high, as "
        "a credit for a domestic top-up tax is a fixed amount in s.194(4) but "
        "shrinks with the rate here. The size and sign of the error after a "
        "cut are not known. The inputs are net of the safe harbours and the "
        "de minimis election. The side-by-side package is in the Finance Bill "
        "2026-27, not yet law; it would let a group whose ultimate parent is "
        "in a qualified territory, such as the United States, elect to have "
        "no top-up amounts for this tax for periods beginning on or after 1 "
        "January 2026. It has no flag here: supply the inputs net of it. Not "
        "modelled: additional top-up amounts (s.206), investment entities, "
        "joint ventures, minority-owned members and currency conversion. "
        "There is no feedback into corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/123",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/128",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/194",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/200",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/202",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/229B",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/264",
        "https://www.gov.uk/government/publications/introduction-of-the-side-by-side-package-and-amendments-to-multinational-top-up-tax-and-domestic-top-up-tax/draft-legislation-accessible-version",
        "https://www.gov.uk/government/publications/budget-2026-overview-of-tax-legislation-and-rates-ootlar/budget-2026-overview-of-tax-legislation-and-rates-ootlar",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.pillar_two
        in_scope = firm("firm_pillar_two_in_scope", period)
        # s.202(2)(b): negative covered taxes on a profit count as nil, so the
        # rate is never below 0%.
        effective_tax_rate = max_(
            firm("firm_pillar_two_multinational_effective_tax_rate", period), 0
        )
        excess_profit = max_(
            firm("firm_pillar_two_multinational_excess_profit", period), 0
        )
        top_up_percentage = max_(p.minimum_rate - effective_tax_rate, 0)
        tax = top_up_percentage * excess_profit
        return where(p.in_effect.multinational_top_up_tax & in_scope, tax, 0)
