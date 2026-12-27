from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    total_over_properties,
    transitional_bills,
)


class firm_supporting_small_business_relief(Variable):
    value_type = float
    entity = Firm
    label = "Supporting Small Business relief of the firm"
    documentation = (
        "Limits the rise in the bill after reliefs for property that lost "
        "small business relief at a revaluation. It needs "
        "firm_rateable_value_march_2023 or firm_rateable_value_march_2026, "
        "and is 0 without them. The relief the property had before is worked "
        "out from that value with the firm's present use and status. "
        "England 2023: at most £600 a year for property that had small "
        "business rate relief. England 2026: at most the larger of £800 and "
        "the transitional cap, a year, for property that had small business "
        "rate relief, the 40% retail, hospitality and leisure relief or the "
        "2023 scheme. Property leaves either scheme for good once its bill "
        "without it is lower. Not for charities or unoccupied property; the "
        "2026 guidance also covers property that became empty later, which is "
        "not modelled. "
        "Scotland, Small Business Transitional Relief: the bill after "
        "reliefs, including retail, hospitality and leisure relief "
        "(firm_scotland_hospitality_rates_relief), is at most the 2022-23 one plus £600, £1,200 and £1,800 "
        "(2023 scheme), or rises by 25%, 50% and 75% of its rise since "
        "2025-26 (2026 scheme, the last two years announced), for property "
        "that had the Small Business Bonus Scheme. "
        "In the 2026 scheme, property that had the 2025-26 mainland "
        "hospitality relief also qualifies (SSI 2026/70 reg 14(1)(a)). "
        "Property that qualified through rural rate relief or the 2017 "
        "scheme, and subsidy limits, are not modelled."
    )
    definition_period = YEAR
    unit = GBP
    reference = [
        "https://www.gov.uk/government/publications/business-rates-relief-2023-supporting-small-business-relief-local-authority-guidance/business-rates-relief-2023-supporting-small-business-relief-local-authority-guidance",
        "https://www.gov.uk/government/publications/business-rates-relief-2026-supporting-small-business-relief-local-authority-guidance/business-rates-relief-2026-supporting-small-business-relief-local-authority-guidance",
        "https://www.legislation.gov.uk/ssi/2025/39/regulation/14",
        "https://www.legislation.gov.uk/ssi/2026/70/regulation/14",
    ]

    def formula(firm, period, parameters):
        bills = transitional_bills(firm, period, parameters)
        return total_over_properties(
            characteristics(firm, period), bills.small_business_relief
        )
