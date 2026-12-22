from policyengine_uk.model_api import *

WALES_GRADES = ("c", "d", "e")
NORTHERN_IRELAND_GRADES = ("2", "3", "4", "5")


def _shortfall(firm, period, block, rate):
    hours = max_(firm(f"firm_agricultural_{block}_hours", period), 0)
    pay = max_(firm(f"firm_agricultural_{block}_pay", period), 0)
    return max_(rate * hours - pay, 0)


class firm_agricultural_wage_cost(Variable):
    value_type = float
    entity = Firm
    label = "Firm cost of meeting agricultural minimum wages"
    documentation = (
        "Extra pay the firm needs to bring its farm workers up to the "
        "agricultural minimum wage in Scotland, Wales or Northern Ireland. "
        "For each block of hours the cost is max(rate x hours - pay, 0). "
        "Blocks: Scotland's single rate for all ages (Agricultural Wages "
        "(Scotland) Order, art. 5); Welsh grades C, D and E (Agricultural "
        "Wages (Wales) Order, Schedule 1); and Northern Ireland grades 2 to 5 "
        "(Agricultural Wages Board Orders). Only the blocks of the firm's "
        "region count, by firm_region; England and an unknown region give 0. "
        "Northern Ireland grades are keyed by published number, whose meaning "
        "changed in 2026 when six grades became five. Each nation gives 0 "
        "before its first confirmed year: Scotland 2024, Wales 2021 and "
        "Northern Ireland 2025. Wales made no 2026 Order, so its 2025 rates "
        "continue. Enter each hour in one farm block or one firm_low_paid_* "
        "block, never both, so each pound is counted once. Not modelled: "
        "overtime, qualification and other allowances, the Scottish "
        "apprentice rate, Welsh grades A and B, Northern Ireland grade 1 "
        "(these follow the national minimum wage) and the 2025-26 Northern "
        "Ireland grade 6. The cost does not feed "
        "firm_paybill_after_minimum_wage. Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.gov.scot/publications/agricultural-wages-scotland-order-no-73-2026/pages/2/",
        "https://www.legislation.gov.uk/wsi/2025/293/made",
        "https://www.gov.wales/agricultural-wages-minimum-rates-pay",
        "https://www.daera-ni.gov.uk/articles/awb-agricultural-rates-pay-orders-and-reports",
    )

    def formula(firm, period, parameters):
        gov = parameters(period).gov
        scotland = gov.scottish_government.agricultural_wages
        wales = gov.welsh_government.agricultural_wages
        northern_ireland = gov.daera.agricultural_wages
        region = firm("firm_region", period)
        regions = region.possible_values
        scotland_cost = scotland.in_effect * _shortfall(
            firm, period, "scotland", scotland.minimum_rate
        )
        wales_cost = wales.in_effect * sum(
            _shortfall(
                firm, period, f"wales_grade_{grade}", getattr(wales, f"grade_{grade}")
            )
            for grade in WALES_GRADES
        )
        northern_ireland_cost = northern_ireland.in_effect * sum(
            _shortfall(
                firm,
                period,
                f"ni_grade_{grade}",
                getattr(northern_ireland, f"grade_{grade}"),
            )
            for grade in NORTHERN_IRELAND_GRADES
        )
        return select(
            [
                region == regions.SCOTLAND,
                region == regions.WALES,
                region == regions.NORTHERN_IRELAND,
            ],
            [scotland_cost, wales_cost, northern_ireland_cost],
            default=0,
        )
