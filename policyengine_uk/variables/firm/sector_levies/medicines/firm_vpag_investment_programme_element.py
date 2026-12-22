from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_vpag_investment_programme_element(Variable):
    value_type = float
    entity = Firm
    label = "VPAG investment programme payment"
    documentation = (
        "Payment by a VPAG member to fund the VPAG Investment Programme: the "
        "premium rate (1.0% in 2026, 0.9% in 2027, 0.3% in 2028, none after "
        "2028) times eligible sales of newer and older medicines. The scheme "
        "text (May 2026 update, paragraphs 4.3 and 5.3) makes it payable in "
        "addition to the headline, basic and top-up payments, including when "
        "the 15% ceiling is reached, so firm_vpag_payment adds it."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_in_vpag"
    reference = (
        "https://assets.publishing.service.gov.uk/media/69f9d311a96f4d06cda76fd8/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-may-2026-update.pdf",
        "https://www.gov.uk/government/publications/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-summary-of-the-heads-of-agreement/2024-voluntary-scheme-for-branded-medicines-pricing-access-and-growth-summary-of-the-heads-of-agreement",
        "https://www.gov.uk/government/publications/voluntary-scheme-aggregate-net-sales-and-payment-information-november-2026/aggregate-net-sales-and-payment-information-november-2026",
    )

    def formula(firm, period, parameters):
        p = parameters(period).gov.dhsc.branded_medicines.vpag
        newer = max_(firm("firm_nhs_sales_newer_medicines", period), 0)
        older = max_(firm("firm_nhs_sales_older_medicines", period), 0)
        size = firm("firm_branded_medicines_sales_for_size_test", period)
        liable = size >= p.small_company_threshold
        return where(liable, p.investment_programme_rate * (newer + older), 0)
