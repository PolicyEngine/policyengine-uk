from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_vpag_payment(Variable):
    value_type = float
    entity = Firm
    label = "VPAG payment"
    documentation = (
        "Payment by a member of the 2024 voluntary scheme for branded "
        "medicines pricing, access and growth (VPAG) to the Department of "
        "Health and Social Care, for the calendar scheme year (1 January to "
        "31 December; each model year reads that year's rates). It is the "
        "headline payment percentage times eligible net NHS sales of newer "
        "medicines (14.5% in 2026, 0% in 2027), plus the basic percentage "
        "(10%) and the firm's average top-up percentage (firm-supplied, at "
        "most 25%) times eligible net sales of older medicines. New active "
        "substance sales are not eligible, and a member whose branded "
        "medicines sales are below £6m pays nothing (tested on "
        "firm_branded_medicines_sales_for_size_test). VPAG members only "
        "(firm_in_vpag). The investment programme premium is added on top "
        "(firm_vpag_investment_programme_element; scheme text paragraphs 4.3 "
        "and 5.3). Not modelled: "
        "the exemption of up to £6m of sales for members with sales of £6m "
        "to £30m, the transitional 19.5% rate of January to March 2024, the "
        "derivation of each product's top-up "
        "rate, and audit reconciliations."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_in_vpag"
    reference = (
        "https://assets.publishing.service.gov.uk/media/69f9d311a96f4d06cda76fd8/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-may-2026-update.pdf",
        "https://www.gov.uk/government/publications/the-2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-payment-percentage-for-2027/the-2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-payment-percentage-for-2027",
        "https://www.gov.uk/government/publications/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-summary-of-the-heads-of-agreement/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-summary-of-the-heads-of-agreement",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dhsc.branded_medicines.vpag
        newer = max_(firm("firm_nhs_sales_newer_medicines", period), 0)
        older = max_(firm("firm_nhs_sales_older_medicines", period), 0)
        size = firm("firm_branded_medicines_sales_for_size_test", period)
        liable = size >= p.small_company_threshold
        top_up = clip(
            firm("firm_older_medicines_top_up_rate", period),
            0,
            p.older_top_up_max_rate,
        )
        payment = p.headline_rate * newer + (p.older_basic_rate + top_up) * older
        investment = firm("firm_vpag_investment_programme_element", period)
        return where(liable, payment, 0) + investment
