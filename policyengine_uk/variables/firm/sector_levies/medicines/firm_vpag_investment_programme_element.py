from policyengine_uk.entities import Firm
from policyengine_uk.model_api import *


class firm_vpag_investment_programme_element(Variable):
    value_type = float
    entity = Firm
    label = "VPAG investment programme element (memo)"
    documentation = (
        "Memo item: the part of a VPAG member's payment that funds the VPAG "
        "Life Sciences Investment Programme, the premium rate (1.0% in 2026, "
        "0.9% in 2027, from the November 2023 heads of agreement) times "
        "eligible sales of newer and older medicines. DHSC's quarterly "
        "tables report it as an element of total scheme payments (Q1 2026: "
        "£31m inside £391m = £266m newer + £125m older), so the model treats "
        "it as inside firm_vpag_payment and it is not added to any total. "
        "This is not settled: the statutory scheme's older rates (11% in "
        "2026, 10.9% in 2027) equal 10% plus the premium, and the scheme "
        "text that would settle it is a PDF that was not read. If the "
        "premium is additional, firm_vpag_payment is understated by this "
        "amount (up to 0.9% of eligible sales in 2027)."
    )
    definition_period = YEAR
    unit = GBP
    defined_for = "firm_in_vpag"
    reference = (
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
