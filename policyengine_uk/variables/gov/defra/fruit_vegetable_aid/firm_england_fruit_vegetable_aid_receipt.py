from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_england_fruit_vegetable_aid_receipt(Variable):
    value_type = float
    entity = Firm
    label = "Fruit and Vegetables Aid Scheme aid received by the firm in England"
    documentation = (
        "Aid to a recognised fruit and vegetable producer organisation's "
        "operational fund in England. The Rural Payments Agency (Defra) pays "
        "it from Exchequer funds. Formula, for a firm whose firm_region is "
        "not Wales, Scotland or Northern Ireland: the lower of "
        "max_share_of_expenditure (50%) of eligible operational programme "
        "expenditure (firm_fruit_vegetable_operational_fund_expenditure) and "
        "max_share_of_marketed_production (4.1%) of the value of marketed "
        "production (firm_fruit_vegetable_marketed_production_value), both "
        "under gov.defra.fruit_vegetable_aid, inputs floored at 0. The model "
        "year reads the scheme (calendar) year, so the rule pays only in "
        "2025: the scheme closed on 31 December 2025 and later years give 0. "
        "The guide's payment deadline is 15 October, so aid for 2025 may "
        "arrive in 2026-27; it stays in the scheme year. Years before 2025 "
        "give 0 because their rates were not checked. Not modelled: the 4.6% "
        "ceiling where extra crisis measures were approved, and the limit on "
        "spending on one measure. The aid is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.uk/guidance/fruit-and-vegetables-aid-scheme-guide",
        "https://www.legislation.gov.uk/eur/2013/1308/article/34",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.defra.fruit_vegetable_aid
        spend = max_(
            firm("firm_fruit_vegetable_operational_fund_expenditure", period), 0
        )
        vmp = max_(firm("firm_fruit_vegetable_marketed_production_value", period), 0)
        aid = min_(
            spend * p.max_share_of_expenditure,
            vmp * p.max_share_of_marketed_production,
        )
        region = firm("firm_region", period)
        regions = region.possible_values
        in_england = (
            (region != regions.WALES)
            & (region != regions.SCOTLAND)
            & (region != regions.NORTHERN_IRELAND)
        )
        return where(in_england, aid, 0)
