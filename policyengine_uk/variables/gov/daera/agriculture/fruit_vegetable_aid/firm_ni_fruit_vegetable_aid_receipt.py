from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_ni_fruit_vegetable_aid_receipt(Variable):
    value_type = float
    entity = Firm
    label = (
        "Fruit and Vegetable Aid Scheme aid received by the firm in Northern Ireland"
    )
    documentation = (
        "Aid to a recognised fruit and vegetable producer organisation's "
        "operational fund in Northern Ireland. DAERA pays it from Exchequer "
        "funds (the devolved budget) from the 2026 scheme year. Formula, for "
        "a firm whose firm_region is Northern Ireland: the lower of "
        "max_share_of_expenditure (50%) of the operational programme "
        "expenditure actually incurred "
        "(firm_fruit_vegetable_operational_fund_expenditure) and "
        "max_share_of_marketed_production (4.1%) of the value of marketed "
        "production (firm_fruit_vegetable_marketed_production_value), both "
        "under gov.daera.agriculture.fruit_vegetable_aid, inputs floored at "
        "0. The model year reads the scheme (calendar) year; later years "
        "carry the rates forward, not a forecast. The rule gives 0 before "
        "2026: the check at source confirmed the rates only for the "
        "DAERA-run scheme. Not modelled: the limit of the members' "
        "contributions actually paid, the 60% rate on request for some "
        "programmes (art. 34(3)) and the 4.6% ceiling for crisis measures. "
        "The aid is not netted off any tax."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/eur/2013/1308/article/34",
        "https://www.daera-ni.gov.uk/articles/fruit-and-vegetable-aid-scheme",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.daera.agriculture.fruit_vegetable_aid
        spend = max_(
            firm("firm_fruit_vegetable_operational_fund_expenditure", period), 0
        )
        vmp = max_(firm("firm_fruit_vegetable_marketed_production_value", period), 0)
        aid = min_(
            spend * p.max_share_of_expenditure,
            vmp * p.max_share_of_marketed_production,
        )
        region = firm("firm_region", period)
        return where(region == region.possible_values.NORTHERN_IRELAND, aid, 0)
