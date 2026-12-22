from policyengine_uk.model_api import *
from policyengine_uk.entities import Firm


class firm_agricultural_flat_rate_sales_to_registered_buyers(Variable):
    label = (
        "Sales to VAT-registered customers, for the VAT agricultural flat rate addition"
    )
    documentation = (
        "The price, excluding the flat rate addition, of the goods and "
        "services from the firm's designated activities that it sold in "
        "the year to VAT-registered customers who are not themselves "
        "flat-rate farmers, on which it charges the addition (VAT Notice "
        "700/46 section 5.1). A part of "
        "firm_agricultural_flat_rate_relevant_supplies. Used only for a "
        "member of the scheme. Defaults to 0; negative values are read as "
        "0."
    )
    entity = Firm
    definition_period = YEAR
    hidden_input = True
    value_type = float
    unit = GBP
    reference = (
        "https://www.legislation.gov.uk/ukpga/1994/23/section/54",
        "https://www.gov.uk/government/publications/vat-notice-70046-agricultural-flat-rate-scheme/vat-notice-70046-agricultural-flat-rate-scheme",
    )
