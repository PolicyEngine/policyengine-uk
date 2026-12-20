from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_domestic_top_up_tax(Variable):
    value_type = float
    entity = Firm
    label = "Domestic top-up tax"
    documentation = (
        "Domestic top-up tax (Finance (No. 2) Act 2023 Part 4), for "
        "accounting periods beginning on or after 31 December 2023: for a "
        "qualifying entity (firm_pillar_two_in_scope), the minimum rate less "
        "the UK effective tax rate (firm_pillar_two_effective_tax_rate), if "
        "positive, with a negative rate read as 0% (s.202(2)(b), with s.132(1) "
        "Step 5), times the firm's share of the UK excess profit "
        "(firm_pillar_two_excess_profit), as s.194(1) computes the total "
        "top-up amount, applied by s.272(1) without the credit for a "
        "qualifying domestic top-up tax (s.272(3)). Not modelled: the "
        "multinational top-up tax (Part 3), including the undertaxed profits "
        "rule from 31 December 2024 (Finance Act 2025 Sch 4 para 10, with "
        "s.123(1)(b)); the UK domestic top-up tax normally "
        "leaves no multinational top-up tax on UK entities, and the "
        "multinational top-up tax a UK parent pays on foreign low-taxed "
        "members is left out. Also not modelled: additional top-up amounts, "
        "qualifying refundable tax credits, the safe harbours (including the "
        "transitional country-by-country reporting safe harbour and the "
        "side-by-side package) and the de minimis exclusion. There is no "
        "feedback into corporation tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2023/30/section/194",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/202",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/270",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/272",
        "https://www.legislation.gov.uk/ukpga/2023/30/section/278",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.pillar_two
        in_scope = firm("firm_pillar_two_in_scope", period)
        # With a UK profit and negative covered taxes, the rate is 0%
        # (s.202(2)(b), with s.132(1) Step 5).
        effective_tax_rate = max_(firm("firm_pillar_two_effective_tax_rate", period), 0)
        excess_profit = max_(firm("firm_pillar_two_excess_profit", period), 0)
        top_up_percentage = max_(p.minimum_rate - effective_tax_rate, 0)
        tax = top_up_percentage * excess_profit
        return where(p.in_effect.domestic_top_up_tax & in_scope, tax, 0)
