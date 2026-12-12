from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    bills_before_other_reliefs,
    characteristics,
    property_values,
    scotland_small_business_share,
    total_over_properties,
)


class firm_scotland_small_business_and_charitable_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish Small Business Bonus Scheme and charitable relief of the firm"
    documentation = (
        "The Small Business Bonus Scheme and charitable rates relief the firm "
        "would get on Scottish rules, the larger of the two on each property. "
        "firm_business_rates_reliefs_before_special_tax_site uses it where "
        "the firm's bill follows Scottish rules. Both are mandatory reliefs "
        "with no time limit, so where either applies, a Scottish freeport or "
        "investment zone site gets no site relief."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1962/9/section/4",
        "https://www.gov.scot/publications/local-government-finance-circular-4-2024/pages/non-domestic-rates-relief/",
    )

    def formula(firm, period, parameters):
        rates = parameters(period).gov.hmrc.business_rates
        facts = characteristics(firm, period)
        values = property_values(firm, period, facts)
        bills = bills_before_other_reliefs(firm, period, parameters)
        charitable = firm("firm_charitable_rate_relief", period)

        # SBBS is reduced by charitable relief but not below nil, so the
        # total is the larger of the two (levying regulations reg 3(4)), on
        # each property.
        scotland_sbbs = bills * scotland_small_business_share(
            rates, facts, values, firm("firm_rateable_value", period)
        )
        scotland_charitable = where(
            facts.charity & facts.occupied, bills * rates.reliefs.charity.rate, 0
        )
        scotland = where(
            facts.by_property,
            total_over_properties(facts, max_(scotland_sbbs, scotland_charitable)),
            max_(scotland_sbbs[0], charitable),
        )
        return scotland
