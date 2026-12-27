from policyengine_uk.model_api import *
from policyengine_uk.utils.firm_business_rates import (
    bill_left_before,
    characteristics,
    months_share,
    property_values,
)


class firm_scotland_fresh_start_relief(Variable):
    value_type = float
    entity = Firm
    label = "Scottish Fresh Start relief of the firm"
    documentation = (
        "Fresh Start (newly re-occupied property) relief in Scotland: no "
        "rates for up to 12 months after a property that was empty for at "
        "least six months is re-occupied, where its rateable value is "
        "£100,000 or less (SSI 2026/68 reg 7). Encoded for 2026-27, the "
        "year those regulations cover, and 2027-28 as announced in the "
        "Scottish Budget 2027-28 (not yet law), when tobacco and vape shops "
        "(firm_is_tobacco_or_vape_shop) are excluded; the announced 65% "
        "second year and 35% third year are not encoded. The relief is the bill left "
        "after the earlier reliefs times firm_scotland_fresh_start_months "
        "over 12, for occupied property. The value test is on the largest "
        "property, and the months on all the firm's properties. In law it "
        "comes before the Small Business Bonus Scheme (reg 3(2)); since "
        "that is a share of the bill the total is the same, but the split "
        "differs, and the £110,000 hospitality relief cap stops the two "
        "commuting exactly. The excluded uses are left to the input."
    )
    definition_period = YEAR
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ssi/2026/68/made",
        "https://www.gov.scot/publications/local-government-finance-circular-7-2026-non-domestic-rates-relief-guidance/pages/non-domestic-rates-relief-information-for-scottish-local-authorities/",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.hmrc.business_rates.scotland.fresh_start
        facts = characteristics(firm, period)
        largest = property_values(firm, period, facts)[0]
        # From 2027-28 (announced) a tobacco or vape shop gets no Fresh Start.
        excluded = (
            parameters(
                period
            ).gov.hmrc.business_rates.scotland.tobacco_and_vape_shops_excluded
            & facts.tobacco_or_vape
        )
        eligible = (
            p.in_effect
            & facts.scotland
            & facts.occupied
            & ~excluded
            & (largest <= p.rateable_value_limit)
        )
        share = months_share(firm("firm_scotland_fresh_start_months", period))
        bill = bill_left_before(firm, period, "firm_scotland_fresh_start_relief")
        return where(eligible, bill * share, 0)
