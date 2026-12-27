from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    property_values,
    total_over_properties,
    transitional_bills,
    wales_small_business_or_charitable_relief,
)


class firm_wales_rhl_rates_relief(Variable):
    value_type = float
    entity = Firm
    label = "Welsh retail, leisure and hospitality rates relief of the firm"
    documentation = (
        "Retail, leisure and hospitality rates relief in Wales: 40% in "
        "2025-26 for retail, leisure and hospitality property, and 15% in "
        "2026-27 for food and drink hospitality (restaurants and cafés, pubs "
        "and bars, live music venues), by firm_rates_relief_property_class. "
        "There is none from 2027-28. It is a share of the bill left after "
        "small business rates relief or charitable relief and after Welsh "
        "transitional relief. The guidance puts it after mandatory reliefs "
        "but does not mention transitional relief; taking transitional "
        "relief first is an assumption. A property that pays the Welsh "
        "retail multiplier gets none in 2026-27, as the guidance excludes "
        "it. The firm's total is capped at £110,000 times "
        "firm_retail_hospitality_leisure_cap_share, since connected "
        "ratepayers share one cap. Only for occupied property. Not "
        "modelled: subsidy control, the need to apply, and council-run "
        "property, which is excluded."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://businesswales.gov.wales/topics-and-guidance/business-tax-rates-and-premises/non-domestic-rates-retail-leisure-and-hospitality-rates-relief-2025-26",
        "https://businesswales.gov.wales/topics-and-guidance/business-tax-rates-and-premises/non-domestic-rates-food-and-drink-hospitality-rates-relief-2026-27",
    )
    defined_for = "firm_property_occupied"

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        p = rates.wales.rhl_relief
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        bills = bills_before_other_reliefs(firm, period, parameters)
        earlier_reliefs = wales_small_business_or_charitable_relief(
            rates, facts, values, bills
        )
        transitional = transitional_bills(firm, period, parameters)
        left = max_(bills - earlier_reliefs - transitional.wales_relief, 0)
        pays_retail_multiplier = facts.wales_retail & (
            values < rates.wales.multipliers.retail_threshold
        )
        property_class = firm("firm_rates_relief_property_class", period)
        rate = where(pays_retail_multiplier, 0, p.rate[property_class])
        cap_share = np.clip(
            firm("firm_retail_hospitality_leisure_cap_share", period), 0, 1
        )
        total = min_(total_over_properties(facts, rate * left), p.cap * cap_share)
        return where(facts.wales, total, 0)
