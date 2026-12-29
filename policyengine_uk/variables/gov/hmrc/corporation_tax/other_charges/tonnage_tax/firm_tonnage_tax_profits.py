from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *

BANDS = ["band_1", "band_2", "band_3", "band_4"]


class firm_tonnage_tax_profits(Variable):
    value_type = float
    entity = Firm
    label = "Firm tonnage tax profits"
    documentation = (
        "Tonnage tax profits of a company that has elected into tonnage "
        "tax: for each qualifying ship it operates or manages, the daily "
        "profit for each 100 tons of net tonnage in each band, times the "
        "days in the period, added up (Finance Act 2000 Schedule 22 "
        "paragraph 4). The bands are marginal. The inputs are the 100-ton "
        "days in each band, summed over ships "
        "(firm_tonnage_tax_operated_hundred_ton_days_band_1 to 4 and the "
        "managed equivalents). The profits are brought into charge to "
        "corporation tax in place of the company's relevant shipping "
        "profits (paragraph 3(1)), so the actual shipping profits must be "
        "left out of firm_taxable_trading_profit."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_liable_to_corporation_tax"
    reference = (
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/22/paragraph/4",
        "https://www.legislation.gov.uk/ukpga/2000/17/schedule/22/part/I",
        "https://www.gov.uk/hmrc-internal-manuals/tonnage-tax-manual/ttm01010",
    )

    def formula(firm, period, parameters):
        p = parameters(
            period
        ).gov.hmrc.corporation_tax.other_charges.tonnage_tax.daily_profit
        total = 0
        for kind in ["operated", "managed"]:
            daily_profit = p[kind]
            for band in BANDS:
                hundred_ton_days = firm(
                    f"firm_tonnage_tax_{kind}_hundred_ton_days_{band}", period
                )
                total = total + daily_profit[band] * hundred_ton_days
        return total
