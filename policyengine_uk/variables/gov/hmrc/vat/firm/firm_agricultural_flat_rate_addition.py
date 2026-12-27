from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_agricultural_flat_rate_addition(Variable):
    label = "VAT agricultural flat rate addition kept by the farmer (memo)"
    documentation = (
        "A memo line, in no total. The flat rate addition, 4% of the price, "
        "that a member of the agricultural flat rate scheme "
        "(firm_agricultural_flat_rate_scheme_member) charges and keeps on "
        "its sales to VAT-registered customers "
        "(firm_agricultural_flat_rate_sales_to_registered_buyers; VATA 1994 "
        "s.54(3) and (4), SI 1992/3221). It is not VAT the farmer pays: the "
        "customer claims it as input tax, so its cost to HMRC is already "
        "inside the customer's firm_input_vat, and counting it here as well "
        "would count it twice. It is not support. 0 for a firm that is not "
        "a member."
    )
    entity = Firm
    definition_period = YEAR
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
        "https://www.legislation.gov.uk/uksi/1992/3221/made",
        "https://www.gov.uk/government/publications/vat-notice-70046-agricultural-flat-rate-scheme/vat-notice-70046-agricultural-flat-rate-scheme",
    )

    def formula(firm, period, parameters):
        rate = parameters(period).gov.hmrc.vat.agricultural_flat_rate.addition_rate
        member = firm("firm_agricultural_flat_rate_scheme_member", period)
        sales = max_(
            firm("firm_agricultural_flat_rate_sales_to_registered_buyers", period), 0
        )
        return where(member, sales * rate, 0)
