from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_tobacco_duty(Variable):
    value_type = float
    entity = Firm
    label = "Tobacco products duty on the firm"
    documentation = (
        "Tobacco products duty on the tobacco products the firm releases for "
        "consumption in the UK, for which the manufacturer, warehousekeeper "
        "or importer is liable (Tobacco Products Duty Act 1979 s.2; Excise "
        "Goods (Holding, Movement and Duty Point) Regulations 2010 regs 5, "
        "6, 8 and 10 to 12). It reads the household gov.hmrc.tobacco_duty.rates, "
        "day-weighted over the fiscal year with 6pm Budget-day changes, so a "
        "rate reform moves this and household tobacco_duty together. In "
        "each part of the year, cigarette duty is the higher of the specific "
        "amount per stick plus the ad valorem share of the retail price, and "
        "the minimum excise tax per stick (Schedule 1, row 1). That is the "
        "rule at the firm's average retail price per stick: when a firm's "
        "brands sit on both sides of the minimum price, averaging "
        "understates its duty, so split it into rows. Cigars, hand-rolling "
        "tobacco, other smoking and chewing tobacco and tobacco for heating "
        "pay a rate per kilogram (rows 2 to 5). Household tobacco_duty "
        "already taxes the same products, so this is never added to "
        "gov_tax. Not modelled: years before 2024-25 (the rate schedule "
        "starts on 22 November 2023), and remission or repayment on exports, "
        "stores and research (s.2(2)). Negative inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1979/7/section/2",
        "https://www.legislation.gov.uk/ukpga/1979/7/section/5",
        "https://www.legislation.gov.uk/ukpga/1979/7/schedule/1",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/5",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/6",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/8",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/11",
        "https://www.legislation.gov.uk/uksi/2010/593/regulation/12",
    )

    def formula_2024(firm, period, parameters):
        sticks = max_(firm("firm_cigarette_sticks", period), 0)
        retail_value = max_(firm("firm_cigarette_retail_value", period), 0)
        kilograms = {
            "hand_rolling": max_(firm("firm_hand_rolling_tobacco_kg", period), 0),
            "cigars": max_(firm("firm_cigars_kg", period), 0),
            "other": max_(firm("firm_other_tobacco_kg", period), 0),
            "heated": max_(firm("firm_heated_tobacco_kg", period), 0),
        }
        total = 0
        for rates, share in fiscal_year_segments(
            parameters.gov.hmrc.tobacco_duty.rates, period.start.year
        ):
            cigarette_duty = max_(
                rates.cigarette_specific * sticks
                + rates.cigarette_ad_valorem * retail_value,
                rates.cigarette_minimum * sticks,
            )
            duty = where(sticks > 0, cigarette_duty, 0)
            for product, quantity in kilograms.items():
                duty += quantity * getattr(rates, product)
            total += duty * share
        return total
