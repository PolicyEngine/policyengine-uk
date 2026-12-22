from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *
from policyengine_uk.utils.excise import fiscal_year_segments


class firm_vaping_products_duty(Variable):
    value_type = float
    entity = Firm
    label = "Vaping products duty on the firm"
    documentation = (
        "Vaping products duty on the vaping liquid the firm releases for "
        "consumption in the UK (Finance Act 2026 s.115): firm_vaping_liquid_ml "
        "divided by the volume unit of 10 millilitres, times the rate of £2.20 "
        "per unit (s.115(2)). The duty starts on 1 October 2026 (s.141(1)). "
        "The rate is day-weighted over the year from 6 April to 5 April, so "
        "2026-27 charges the year's volume, spread evenly, on 187 of 365 days. "
        "Stockpiling before October makes that even spread rough in 2026-27, "
        "and stamped products produced or imported before 1 October 2026 are "
        "charged as though produced on that day (s.141(2)), a one-day lump the "
        "even spread misses. The duty point and the person liable follow the "
        "general excise rules; in practice the payer is the manufacturer, "
        "warehousekeeper or importer. No household vaping duty exists. Not "
        "modelled: years before 2026-27 (0), rounding the duty down to the "
        "penny on each product (s.115(2)), and duty stamps. Approved stamp "
        "holders buy duty stamps from HMRC's appointed supplier at £14.47 per "
        "1,000 (HMRC notice, updated 15 December 2026); this is a cost of "
        "complying, paid to the supplier, and is in no firm total. Negative "
        "inputs count as 0."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/2026/11/section/115",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/116",
        "https://www.legislation.gov.uk/ukpga/2026/11/section/141",
    )

    def formula_2026(firm, period, parameters):
        volume_unit = parameters(period).gov.hmrc.vaping_products_duty.volume_unit
        units = max_(firm("firm_vaping_liquid_ml", period), 0) / volume_unit
        schedule = {"rate": parameters.gov.hmrc.vaping_products_duty.children["rate"]}
        total = 0
        for rates, share in fiscal_year_segments(schedule, period.start.year):
            total += units * rates.rate * share
        return total
