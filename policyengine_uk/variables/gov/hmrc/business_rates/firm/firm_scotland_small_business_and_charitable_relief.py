from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm
from policyengine_uk.utils.firm_business_rates import (
    characteristics,
    scotland_mandatory_reliefs,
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
        "with no time limit, so a Scottish freeport or investment zone site "
        "gets no site relief on a property where either applies. From "
        "2027-28 (Scottish Budget 2027-28, announced, not yet law) a tobacco "
        "or vape shop (firm_is_tobacco_or_vape_shop) gets no Bonus Scheme "
        "relief."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1962/9/section/4",
        "https://www.gov.scot/publications/local-government-finance-circular-4-2024/pages/non-domestic-rates-relief/",
    )

    def formula(firm, period, parameters):
        return total_over_properties(
            characteristics(firm, period),
            scotland_mandatory_reliefs(firm, period, parameters),
        )
