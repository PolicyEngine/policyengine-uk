from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    multiplier,
    property_values,
    total_over_properties,
)


class firm_business_rates_multiplier(Variable):
    value_type = float
    entity = Firm
    label = "Business rates multiplier for the firm's property"
    documentation = (
        "The non-domestic rating multiplier, in pounds per pound of rateable "
        "value, for the firm's property, chosen by firm_region. "
        "England: a small business multiplier applies below the small "
        "business threshold (£51,000), the standard one from there, and from "
        "2026-27 the high-value multiplier at £500,000 or more. From 2026-27 "
        "qualifying retail, hospitality and leisure (RHL) properties below "
        "£500,000 pay the lower RHL multipliers. The small multiplier is "
        "chosen by rateable value alone from 2024-25; before then unoccupied "
        "and charity property paid the standard multiplier. The RHL "
        "multipliers apply to occupied property only. The 1p Transitional Relief "
        "Supplement is separate (firm_transitional_relief_supplement). "
        "From 2023-24 a firm with firm_in_city_of_london has the City of "
        "London premium added to its multiplier. "
        "Wales: one multiplier to 2025-26. From 2026-27 the retail "
        "multiplier for shops, kiosks, pharmacies and post offices below "
        "£51,000 (firm_is_wales_retail_property), the higher multiplier "
        "above £100,000 unless the property has one of the 19 excluded "
        "public-service descriptions "
        "(firm_is_wales_higher_multiplier_excluded), and the standard "
        "multiplier otherwise (WSI 2025/1163 regs 3 and 4). "
        "From 2027-28 WSI 2026/133 renames the retail multiplier the lower "
        "multiplier and widens it to 37 descriptions, adding hospitality, "
        "visitor accommodation and leisure property such as pubs, cafés, "
        "restaurants, hotels, gymnasiums and theatres, still below £51,000. "
        "firm_is_wales_retail_property then means any of them. Those "
        "regulations are made and start on 1 April 2027; the 2027-28 Welsh "
        "multipliers are announced, not yet law. "
        "Scotland: the basic property rate, plus the intermediate property "
        "supplement above £51,000 up to £100,000, or the higher property "
        "supplement above £100,000. Northern Ireland: the regional rate plus "
        "the council's district rate, or the simple mean of the councils' "
        "district rates where no district is given. Each limit is tested on "
        "each property. A firm with several properties that gives "
        "firm_largest_property_rateable_value gets the average of its "
        "properties' multipliers, weighted by value; otherwise its rateable "
        "value is treated as one property."
    )
    definition_period = YEAR
    unit = "/1"
    reference = [
        "https://www.legislation.gov.uk/ukpga/1988/41/schedule/4ZA",
        "https://www.gov.uk/government/publications/52025-confirmation-of-budget-package-and-the-non-domestic-rating-multipliers-for-20262027/52025-confirmation-of-budget-package-and-the-non-domestic-rating-multipliers-for-20262027",
        "https://businesswales.gov.wales/non-domestic-rates-multipliers",
        "https://www.legislation.gov.uk/wsi/2025/1163/made",
        "https://www.legislation.gov.uk/wsi/2026/133/made",
        "https://www.gov.wales/written-statement-non-domestic-rates-support-2027-28",
        "https://www.legislation.gov.uk/ssi/2026/68/made",
    ]

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        by_group = multiplier(rates, facts, values)
        total = firm("firm_rateable_value", period)
        average = total_over_properties(facts, values * by_group) / max_(total, 1)
        return where(facts.by_property & (total > 0), average, by_group[0])
