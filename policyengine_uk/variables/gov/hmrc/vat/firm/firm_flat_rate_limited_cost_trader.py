from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.flat_rate_scheme import limited_cost_trader


class firm_flat_rate_limited_cost_trader(Variable):
    label = "Limited cost trader under the VAT flat rate scheme"
    documentation = (
        "Whether the firm is a limited cost trader, which pays the limited "
        "cost trader rate whatever its category (reg 55KA). Where "
        "firm_flat_rate_relevant_goods_supplied is true, it is one if its "
        "spending on relevant goods including VAT "
        "(firm_flat_rate_relevant_goods_expenditure) is less than the higher "
        "of 2% of its VAT-inclusive flat rate turnover and £1,000 (reg "
        "55A(4)); otherwise firm_is_limited_cost_trader is used. The "
        "comparison is exact, on turnover worked out again from each supply "
        "to the penny and output VAT at the VAT rates, unless "
        "firm_flat_rate_turnover is supplied or defined otherwise. It is "
        "exact where each supply is under £131,072: above that, single "
        "precision stores a supply only to 1.5625p or more. The test is "
        "applied to the year, while the law applies it to each VAT period "
        "(£250 a quarter), so a firm with lumpy spending can be a limited "
        "cost trader in some quarters only. False before 1 April 2017, when "
        "the rules began."
    )
    entity = Firm
    definition_period = YEAR
    value_type = bool
    reference = (
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55A",
        "https://www.legislation.gov.uk/uksi/1995/2518/regulation/55KA",
    )

    def formula(firm, period, parameters):
        return limited_cost_trader(
            firm, period, parameters(period), firm("firm_flat_rate_turnover", period)
        )
